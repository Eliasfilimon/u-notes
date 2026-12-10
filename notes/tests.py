from django.contrib.auth.models import User
from django.test import TestCase, SimpleTestCase, override_settings
from django.urls import reverse
from unittest.mock import patch
from types import SimpleNamespace

from .models import Course, Note, SharedNote, Topic, Flashcard, FlashcardProgress, StudyReminder
from .views import use_gemini_summarization, use_gemini_flashcards, use_groq
import requests


@override_settings(GEMINI_API_KEY='test-key', GEMINI_MODEL='test-model')
class GeminiIntegrationTests(SimpleTestCase):
    @patch('notes.views.genai.Client')
    def test_summary_uses_configured_model(self, client):
        client.return_value.models.generate_content.return_value = SimpleNamespace(text='  Summary  ')
        self.assertEqual(use_gemini_summarization('Study content'), 'Summary')
        self.assertEqual(client.call_args.kwargs['api_key'], 'test-key')
        self.assertEqual(client.call_args.kwargs['http_options'].timeout, 15000)
        self.assertEqual(client.return_value.models.generate_content.call_args.kwargs['model'], 'test-model')

    @patch('notes.views.genai.Client')
    def test_empty_and_failed_summary_return_fallback_signal(self, client):
        client.return_value.models.generate_content.return_value = SimpleNamespace(text='  ')
        self.assertIsNone(use_gemini_summarization('Content'))
        client.return_value.models.generate_content.side_effect = RuntimeError('sensitive error')
        with self.assertLogs('notes.views', level='WARNING') as logs:
            self.assertIsNone(use_gemini_summarization('Content'))
        self.assertNotIn('sensitive error', str(logs.output))

    @override_settings(GEMINI_API_KEY='')
    @patch('notes.views.genai.Client')
    def test_missing_key_never_calls_provider(self, client):
        self.assertIsNone(use_gemini_summarization('Content'))
        self.assertIsNone(use_gemini_flashcards('Content'))
        client.assert_not_called()

    @patch('notes.views.genai.Client')
    def test_flashcards_validate_structured_output(self, client):
        client.return_value.models.generate_content.return_value = SimpleNamespace(
            text='[{"question": " Q? ", "answer": " A "}, null, {"question": "", "answer": "x"}, {"question": 3, "answer": "x"}]'
        )
        self.assertEqual(use_gemini_flashcards('Content'), [{'question': 'Q?', 'answer': 'A'}])
        self.assertEqual(client.return_value.models.generate_content.call_args.kwargs['config'].response_mime_type, 'application/json')

    @patch('notes.views.genai.Client')
    def test_malformed_and_failed_flashcards_return_fallback_signal(self, client):
        client.return_value.models.generate_content.return_value = SimpleNamespace(text='not json')
        self.assertIsNone(use_gemini_flashcards('Content'))
        client.return_value.models.generate_content.return_value = SimpleNamespace(text='[]')
        self.assertIsNone(use_gemini_flashcards('Content'))
        client.return_value.models.generate_content.side_effect = TimeoutError()
        with self.assertLogs('notes.views', level='WARNING'):
            self.assertIsNone(use_gemini_flashcards('Content'))

    @patch('notes.views.genai.Client')
    def test_input_is_limited(self, client):
        client.return_value.models.generate_content.return_value = SimpleNamespace(text='Summary')
        use_gemini_summarization('x' * 2000 + 'SHOULD_NOT_BE_SENT')
        self.assertNotIn('SHOULD_NOT_BE_SENT', client.return_value.models.generate_content.call_args.kwargs['contents'])


@override_settings(AI_PROVIDER='groq', GROQ_API_KEY='test-key', GROQ_MODEL='test-model')
class GroqIntegrationTests(SimpleTestCase):
    @patch('notes.views.requests.post')
    def test_summary_request_and_limit(self, post):
        post.return_value.json.return_value = {'choices': [{'message': {'content': ' Summary '}}]}
        self.assertEqual(use_groq('x' * 2000 + 'SECRET_SUFFIX'), 'Summary')
        kwargs = post.call_args.kwargs
        self.assertEqual(kwargs['json']['model'], 'test-model')
        self.assertEqual(kwargs['timeout'], (5, 15))
        self.assertEqual(kwargs['headers']['Authorization'], 'Bearer test-key')
        self.assertNotIn('SECRET_SUFFIX', kwargs['json']['messages'][1]['content'])

    @patch('notes.views.requests.post')
    def test_flashcards_validate_response(self, post):
        post.return_value.json.return_value = {'choices': [{'message': {'content':
            '{"cards":[{"question":" Q? ","answer":" A "},{"question":"","answer":"x"},null]}'}}]}
        self.assertEqual(use_groq('content', flashcards=True), [{'question': 'Q?', 'answer': 'A'}])
        self.assertEqual(post.call_args.kwargs['json']['response_format'], {'type': 'json_object'})

    @patch('notes.views.requests.post')
    def test_failure_and_malformed_response_fall_back(self, post):
        post.return_value.json.return_value = {'choices': [{'message': {'content': 'invalid'}}]}
        with self.assertLogs('notes.views', level='WARNING'):
            self.assertIsNone(use_groq('content', flashcards=True))
        post.side_effect = requests.Timeout('private detail')
        with self.assertLogs('notes.views', level='WARNING') as logs:
            self.assertIsNone(use_groq('content'))
        self.assertNotIn('private detail', str(logs.output))

    @override_settings(GROQ_API_KEY='')
    @patch('notes.views.requests.post')
    def test_missing_key_never_calls_provider(self, post):
        self.assertIsNone(use_groq('content'))
        post.assert_not_called()


class SharedNoteAccessTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username='owner', password='password')
        self.viewer = User.objects.create_user(username='viewer', password='password')
        self.editor = User.objects.create_user(username='editor', password='password')
        self.stranger = User.objects.create_user(username='stranger', password='password')
        self.course = Course.objects.create(name='Biology', course_code='BIO101', owner=self.owner)
        self.topic = Topic.objects.create(name='Cells', course=self.course, owner=self.owner)
        self.note = Note.objects.create(
            title='Cell structure', content='<p>Cells are living units.</p>',
            owner=self.owner, topic=self.topic,
        )
        SharedNote.objects.create(note=self.note, shared_by=self.owner, shared_with=self.viewer)
        SharedNote.objects.create(
            note=self.note, shared_by=self.owner, shared_with=self.editor, can_edit=True,
        )

    def url(self, name):
        return reverse(name, args=[self.note.pk])

    def test_owner_and_recipients_can_view_but_stranger_cannot(self):
        for user in (self.owner, self.viewer, self.editor):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                response = self.client.get(self.url('note_detail'))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'Cell structure')
        self.client.force_login(self.stranger)
        self.assertEqual(self.client.get(self.url('note_detail')).status_code, 404)

    def test_read_only_recipient_cannot_edit(self):
        self.client.force_login(self.viewer)
        self.assertNotContains(self.client.get(self.url('note_detail')), 'Edit Note')
        self.assertEqual(self.client.get(self.url('note_update')).status_code, 404)
        self.assertEqual(self.client.post(self.url('note_update'), {
            'title': 'Changed', 'content': 'Changed',
        }).status_code, 404)
        self.note.refresh_from_db()
        self.assertEqual(self.note.title, 'Cell structure')

    def test_editor_can_edit_but_cannot_move_note(self):
        other_course = Course.objects.create(name='Other', course_code='OTHER', owner=self.editor)
        other_topic = Topic.objects.create(name='Other topic', course=other_course, owner=self.editor)
        self.client.force_login(self.editor)
        self.assertContains(self.client.get(self.url('note_detail')), 'Edit Note')
        response = self.client.post(self.url('note_update'), {
            'title': 'Updated', 'content': '<p>Updated content</p>', 'topic': other_topic.pk,
        })
        self.assertRedirects(response, self.url('note_detail'))
        self.note.refresh_from_db()
        self.assertEqual(self.note.title, 'Updated')
        self.assertEqual(self.note.topic, self.topic)
        self.assertEqual(self.note.owner, self.owner)

    def test_owner_can_change_topic(self):
        topic = Topic.objects.create(name='Genetics', course=self.course, owner=self.owner)
        self.client.force_login(self.owner)
        response = self.client.post(self.url('note_update'), {
            'title': 'Updated', 'content': '<p>Content</p>', 'topic': topic.pk,
        })
        self.assertRedirects(response, reverse('note_list'))
        self.note.refresh_from_db()
        self.assertEqual(self.note.topic, topic)

    def test_revoked_share_removes_access(self):
        SharedNote.objects.filter(note=self.note, shared_with=self.editor).delete()
        self.client.force_login(self.editor)
        self.assertEqual(self.client.get(self.url('note_detail')).status_code, 404)
        self.assertEqual(self.client.get(self.url('note_update')).status_code, 404)

    def test_markdown_export_for_owner_and_shared_users(self):
        for user in (self.owner, self.viewer, self.editor):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                response = self.client.get(self.url('export_note_markdown'))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, '# Cell structure')
                self.assertContains(response, 'Cells are living units.')
                self.assertEqual(response['Content-Type'], 'text/markdown')

    def test_stranger_cannot_export(self):
        self.client.force_login(self.stranger)
        self.assertRedirects(self.client.get(self.url('export_note_markdown')), reverse('note_list'))

    def test_read_only_recipient_cannot_upload_voice_notes(self):
        self.client.force_login(self.viewer)
        self.assertNotContains(self.client.get(self.url('voice_notes')), 'Add Voice Note')
        self.assertEqual(self.client.post(self.url('voice_notes')).status_code, 403)

    def test_search_filters_are_scoped_to_owner(self):
        self.client.force_login(self.owner)
        response = self.client.get(reverse('search_results'), {'course': self.course.pk, 'q': 'cells'})
        self.assertContains(response, 'Cell structure')
        self.client.force_login(self.stranger)
        self.assertNotContains(self.client.get(reverse('search_results'), {'q': 'cells'}), 'Cell structure')

    def test_flashcard_progress_is_owned_and_filtered(self):
        card = Flashcard.objects.create(note=self.note, question='What?', answer='Cells')
        url = reverse('review_flashcard', args=[self.note.pk, card.pk])
        self.client.force_login(self.stranger)
        self.assertEqual(self.client.post(url, {'rating': 'known'}).status_code, 404)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(url, {'rating': 'known'}).status_code, 302)
        self.assertFalse(FlashcardProgress.objects.get(user=self.owner, flashcard=card).needs_practice)
        self.assertNotContains(self.client.get(self.url('view_flashcards'), {'practice': '1'}), 'What?')

    def test_reminders_cannot_reference_another_users_note(self):
        self.client.force_login(self.stranger)
        self.client.post(reverse('reminders'), {'note': self.note.pk, 'due_at': '2030-01-01T12:00'})
        self.assertFalse(StudyReminder.objects.exists())
        self.client.force_login(self.owner)
        self.client.post(reverse('reminders'), {'note': self.note.pk, 'due_at': '2030-01-01T12:00'})
        reminder = StudyReminder.objects.get()
        self.client.force_login(self.stranger)
        self.assertEqual(self.client.post(reverse('complete_reminder', args=[reminder.pk])).status_code, 404)

    def test_course_codes_are_unique_per_user(self):
        self.client.force_login(self.stranger)
        response = self.client.post(reverse('course_create'), {'name': 'Biology', 'course_code': 'BIO101'})
        self.assertRedirects(response, reverse('course_list'))
        response = self.client.post(reverse('course_create'), {'name': 'Again', 'course_code': 'BIO101'})
        self.assertContains(response, 'already have a course')

    def test_onboarding_leads_through_course_topic_and_note(self):
        self.client.force_login(self.stranger)
        session = self.client.session
        session['onboarding'] = True
        session.save()
        response = self.client.post(reverse('course_create'), {'name': 'Chemistry', 'course_code': 'CHEM101'})
        self.assertRedirects(response, reverse('topic_create'))
        course = Course.objects.get(owner=self.stranger)
        response = self.client.post(reverse('topic_create'), {'name': 'Atoms', 'course': course.pk})
        self.assertRedirects(response, reverse('note_create'))
        topic = Topic.objects.get(owner=self.stranger)
        response = self.client.post(reverse('note_create'), {'title': 'Atoms', 'content': '<p>Notes</p>', 'topic': topic.pk})
        note = Note.objects.get(owner=self.stranger)
        self.assertRedirects(response, reverse('note_detail', args=[note.pk]))
        self.assertNotIn('onboarding', self.client.session)

    @override_settings(GEMINI_API_KEY='')
    def test_ai_views_use_local_fallback_without_key(self):
        self.client.force_login(self.owner)
        summary = self.client.post(self.url('note_summarize'))
        self.assertContains(summary, 'Local fallback')
        self.assertContains(summary, 'Cells are living units')
        cards = self.client.post(self.url('generate_flashcards'))
        self.assertContains(cards, 'Local fallback')
        self.assertTrue(Flashcard.objects.filter(note=self.note).exists())

    @override_settings(GEMINI_API_KEY='test-key')
    @patch('notes.views.genai.Client')
    def test_ai_views_use_gemini_and_reject_unauthorized_access(self, client):
        client.return_value.models.generate_content.return_value = SimpleNamespace(text='Gemini result')
        self.client.force_login(self.stranger)
        self.assertEqual(self.client.post(self.url('note_summarize')).status_code, 404)
        client.assert_not_called()
        self.client.force_login(self.owner)
        response = self.client.post(self.url('note_summarize'))
        self.assertContains(response, 'Gemini result')
        self.assertContains(response, 'Generated using: Google Gemini')

    @override_settings(AI_PROVIDER='groq', GROQ_API_KEY='test-key', GROQ_MODEL='test-model')
    @patch('notes.views.requests.post')
    def test_groq_views_show_provider_and_save_cards(self, post):
        self.client.force_login(self.owner)
        post.return_value.json.return_value = {'choices': [{'message': {'content': 'A summary'}}]}
        self.assertContains(self.client.get(self.url('note_summarize')), 'to Groq')
        self.assertContains(self.client.post(self.url('note_summarize')), 'Generated using: Groq')
        post.return_value.json.return_value = {'choices': [{'message': {'content':
            '{"cards":[{"question":"What are cells?","answer":"Living units."}]}'}}]}
        response = self.client.post(self.url('generate_flashcards'))
        self.assertContains(response, 'Generated using: Groq')
        self.assertTrue(Flashcard.objects.filter(note=self.note, question='What are cells?').exists())
