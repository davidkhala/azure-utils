import os
import time
import unittest

from davidkhala.azure import AzTokenCredential, TokenProvider, default_scopes
from davidkhala.azure.http import HttpClientSecretCredential, request_token

TENANT_ID = os.environ.get('TENANT_ID')
CLIENT_ID = os.environ.get('CLIENT_ID')
CLIENT_SECRET = os.environ.get('CLIENT_SECRET')
LIVE_READY = all([TENANT_ID, CLIENT_ID, CLIENT_SECRET])


@unittest.skipUnless(LIVE_READY, "Requires TENANT_ID, CLIENT_ID, CLIENT_SECRET")
class HttpAuthCase(unittest.TestCase):
    def test_request_token(self):
        t = request_token(TENANT_ID, CLIENT_ID, CLIENT_SECRET)
        self.assertIsInstance(t.token, str)
        self.assertTrue(t.token)
        self.assertGreater(t.expires_on, time.time())

    def test_credential(self):
        cred = HttpClientSecretCredential(TENANT_ID, CLIENT_ID, CLIENT_SECRET)
        self.assertIsInstance(cred, AzTokenCredential)
        self.assertIsInstance(cred, TokenProvider)
        t1 = cred.get_token(*default_scopes)
        t2 = cred.get_token(*default_scopes)
        self.assertTrue(t1.token)
        self.assertEqual(t1, t2)  # cached


if __name__ == '__main__':
    unittest.main()
