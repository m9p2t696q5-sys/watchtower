import os
import unittest
from datetime import datetime
from unittest.mock import patch, Mock
from watchtower.llm import generate
from watchtower.scheduled import due_slot


class MigrationTests(unittest.TestCase):
    def test_delivery_windows(self):
        for hour, minute, expected in [(8,29,None),(8,30,'morning'),(11,30,None),
                                        (13,46,None),(20,0,'evening'),(22,59,'evening'),(23,0,None)]:
            self.assertEqual(due_slot(datetime(2026,12,18,hour,minute)),expected)

    @patch('watchtower.llm.requests.post')
    def test_responses(self, post):
        post.return_value = Mock(ok=True)
        post.return_value.json.return_value = {'status':'completed','output':[
            {'type':'reasoning','content':[]},
            {'type':'message','content':[{'type':'output_text','text':'OK'}]}]}
        self.assertEqual(generate('system','user',api_key='test'), 'OK')
        payload = post.call_args.kwargs['json']
        self.assertFalse(payload['store'])
        self.assertEqual(payload['model'],'gpt-6.1-sol')
        self.assertTrue(post.call_args.args[0].endswith('/v1/responses'))

    @patch('watchtower.llm.requests.post')
    def test_incomplete_is_not_a_valid_report(self, post):
        post.return_value = Mock(ok=True)
        post.return_value.json.return_value = {'status':'incomplete','output_text':'partial'}
        with self.assertRaises(RuntimeError):
            generate('system','user',api_key='test')
        self.assertEqual(post.call_count,1)

if __name__ == '__main__':
    unittest.main()
