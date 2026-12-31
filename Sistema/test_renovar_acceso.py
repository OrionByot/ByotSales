import unittest
from unittest.mock import Mock,patch
from types import SimpleNamespace
from renovar_acceso import required_fields,replacement
from app import App
class CredentialRenewalTests(unittest.TestCase):
    def test_fields(self):
        self.assertEqual(required_fields('password'),('password',))
        self.assertEqual(required_fields('email'),('email',))
        self.assertEqual(required_fields('email',True),('email','password'))
        self.assertEqual(required_fields('credentials'),('email','password'))
        self.assertEqual(required_fields('missing'),('email','password'))
    def test_keep_unchanged_field(self):
        old={'usuario':'old@example.invalid','clave':'fake-old'}
        self.assertEqual(replacement('password',old,'ignored','fake-new'),('old@example.invalid','fake-new'))
        self.assertEqual(replacement('email',old,'new@example.invalid','ignored'),('new@example.invalid','fake-old'))
        self.assertEqual(replacement('credentials',old,'new@example.invalid','fake-new'),('new@example.invalid','fake-new'))
        with self.assertRaises(ValueError):replacement('credentials',old,'new@example.invalid','')
        with self.assertRaises(ValueError):replacement('password',None,'','fake-new')
    def test_failure_suspends_job_and_prompts(self):
        retry=Mock()
        owner=SimpleNamespace(_credential_retry=retry,manual_fetch_busy=True,updating=True,
              comparison_job=None,update_summary=None,db=Mock(),status=Mock(),
              update_button=Mock(),close_idle_collector=Mock(return_value=True),
              request_credential_renewal=Mock())
        with patch('estados.stop_states') as stop:
            self.assertTrue(App.handle_credential_failure(owner,'password'))
            stop.assert_called_once_with(owner.db)
        self.assertFalse(owner.updating);self.assertFalse(owner.manual_fetch_busy)
        owner.request_credential_renewal.assert_called_once_with('password',retry)
        retry.assert_not_called()
        self.assertIsNone(owner._credential_retry)
    def test_untyped_error_is_not_credential_rejection(self):
        self.assertFalse(App.handle_credential_failure(SimpleNamespace(),None))
        self.assertFalse(App.handle_credential_failure(SimpleNamespace(),'network'))
