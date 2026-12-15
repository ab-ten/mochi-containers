import unittest

import httpx

from random_articles import decode_location, fetch_article, parse_weights, select_contents


class RandomArticlesTest(unittest.IsolatedAsyncioTestCase):
  def test_weights(self):
    weights = parse_weights('{"ja":7,"en":3,"disabled":0}')
    self.assertEqual(weights, {"ja": 7, "en": 3, "disabled": 0})
    self.assertTrue(set(select_contents(weights, 100)) <= {"ja", "en"})
    self.assertEqual(select_contents({"ja":1, "en":0}, 5), ["ja"]*5)
    self.assertEqual(select_contents(weights, 2, "disabled"), ["disabled"]*2)

  def test_invalid_weights(self):
    for raw in ('{}', '[]', '{"a":0}', '{"a":-1}', '{"a":true}',
                '{"a":1.5}', '{"a":1,"a":2}', '{"a/b":1}'):
      with self.subTest(raw=raw), self.assertRaises(ValueError):
        parse_weights(raw)

  def test_invalid_selection(self):
    for count in (0, 101, True):
      with self.assertRaises(ValueError):
        select_contents({"ja":1}, count)
    with self.assertRaises(ValueError):
      select_contents({"ja":1}, 1, "unknown")

  def test_decode(self):
    self.assertEqual(decode_location('/content/ja/%E4%BB%AE%E6%83%B3%E8%A8%98%E6%86%B6'),
                     {"content":"ja", "entry_path":"仮想記憶", "title":"仮想記憶"})
    self.assertEqual(decode_location('http://kiwix/content/en/C++%2FTest_name?x=1')["entry_path"],
                     'C++/Test_name')
    self.assertEqual(decode_location('/content/en/A%2520B')["entry_path"], 'A%20B')
    with self.assertRaises(ValueError):
      decode_location('/other/en/entry')

  async def test_fetch_no_redirect(self):
    calls = []
    def handler(request):
      calls.append(request.url.path)
      self.assertEqual(request.url.params['content'], 'ja')
      return httpx.Response(302, headers={'Location':'/content/ja/C++'})
    async with httpx.AsyncClient(base_url='http://kiwix', transport=httpx.MockTransport(handler)) as client:
      self.assertEqual((await fetch_article(client, 'ja'))['title'], 'C++')
    self.assertEqual(calls, ['/random'])

  async def test_fetch_errors(self):
    for status, headers in ((404, {}), (302, {}), (302, {'Location':'/wrong'})):
      transport = httpx.MockTransport(lambda request: httpx.Response(status, headers=headers))
      async with httpx.AsyncClient(base_url='http://kiwix', transport=transport) as client:
        with self.assertRaises(ValueError):
          await fetch_article(client, 'ja')


if __name__ == '__main__':
  unittest.main()
