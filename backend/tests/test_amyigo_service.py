import unittest
from unittest.mock import patch

from app.services.amyigo_service import (
    AMYIGO_CAPTCHA_URL,
    AMYIGO_LOGIN_URL,
    AMYIGO_USER_URL,
    _detail_contains_tracking,
    _find_event_time,
    _login,
    _parse_order_list,
    _parse_detail_freight,
    _parse_tracking_events,
    _query_order_list,
)
from app.services.order_service import _get_transit_source_type
from app.schemas.order import OrderErpSyncRequest


ORDER_LIST_HTML = """
<table>
  <tr><th>编号</th><th>收件人</th><th>代号</th><th>物流单号</th><th>状态</th><th>操作</th></tr>
  <tr>
    <td>3390</td><td>MYT-1210</td><td>5320</td><td>KY-H3390</td><td>已发货</td>
    <td><a href="user.html?act=order_detail&amp;order_id=2891&amp;type=0">查看</a></td>
  </tr>
</table>
"""

DETAIL_HTML = """
<table>
  <tr><td>渠 道：</td><td>West西马海运【大包】</td></tr>
  <tr><td>总计：</td><td>1681.44</td></tr>
  <tr><th>编号</th><th>快递公司</th><th>快递单号</th><th>件数</th><th>状态</th></tr>
  <tr><td>1</td><td></td><td>800214544761</td><td>8</td><td>已到仓库</td></tr>
</table>
"""

TRACKING_HTML = """
<table id="queryResult2"><tbody>
  <tr><td>2026/8/25 17:28:21</td><td>&nbsp;</td><td>海关已放行</td><td>中国</td></tr>
  <tr><td>2026/8/24 18:59:33</td><td>&nbsp;</td><td>装柜完成，报关出口中</td><td>中国</td></tr>
  <tr><td>2026/8/22 19:11:40</td><td>&nbsp;</td><td>已取件</td><td>中国</td></tr>
</tbody></table>
"""


class _FakeResponse:
    def __init__(self, *, text="", content=b"", json_data=None):
        self.text = text
        self.content = content
        self.encoding = "utf-8"
        self.apparent_encoding = "utf-8"
        self._json_data = json_data

    def raise_for_status(self):
        return None

    def json(self):
        return self._json_data


class _FakeSession:
    def __init__(self):
        self.get_calls = []
        self.post_calls = []

    def get(self, url, **kwargs):
        self.get_calls.append((url, kwargs))
        if url == AMYIGO_CAPTCHA_URL:
            return _FakeResponse(content=b"captcha-image")
        return _FakeResponse(text='<a href="user.html?act=order_list">用户中心</a><a>退出</a>')

    def post(self, url, **kwargs):
        self.post_calls.append((url, kwargs))
        return _FakeResponse(text='<a href="user.html?act=order_list">用户中心</a><a>退出</a>')


class AmyigoServiceTests(unittest.TestCase):
    def test_amyigo_freight_uses_first_leg_fee_field(self):
        payload = OrderErpSyncRequest(first_leg_fee_amount=1681.44)

        self.assertEqual(payload.first_leg_fee_amount, 1681.44)
        self.assertNotIn("domestic_sea_fee", OrderErpSyncRequest.model_fields)

    def test_parses_shipping_number_and_detail_url_from_filtered_order_list(self):
        result = _parse_order_list(ORDER_LIST_HTML)

        self.assertIsNotNone(result)
        self.assertEqual(result.shipping_no, "KY-H3390")
        self.assertEqual(
            result.detail_url,
            "user.html?act=order_detail&order_id=2891&type=0",
        )

    def test_detail_must_contain_the_domestic_tracking_number(self):
        self.assertTrue(_detail_contains_tracking(DETAIL_HTML, "800214544761"))
        self.assertFalse(_detail_contains_tracking(DETAIL_HTML, "NOT-FOUND"))

    def test_parses_sea_or_air_freight_total_from_order_detail(self):
        channel, total = _parse_detail_freight(DETAIL_HTML)

        self.assertEqual(channel, "West西马海运【大包】")
        self.assertEqual(total, 1681.44)

    def test_parses_tracking_popup_and_maps_customs_release_to_departure(self):
        events = _parse_tracking_events(TRACKING_HTML)

        self.assertEqual(len(events), 3)
        self.assertEqual(events[0]["status"], "海关已放行")
        self.assertEqual(_find_event_time(events, ("已放行",)), "2026/8/25 17:28:21")

    def test_amyigo_has_its_own_erp_source_type(self):
        self.assertEqual(_get_transit_source_type("amyigo"), "AMYIGO")

    @patch("app.services.amyigo_service._recognize_captcha", return_value="A123")
    def test_login_uses_one_session_for_captcha_submit_and_verification(self, _mock_recognize):
        session = _FakeSession()

        _login(
            session,
            username="amyigo-user",
            password="amyigo-password",
            captcha_account="bingtop-user",
            captcha_password="bingtop-password",
        )

        self.assertEqual([call[0] for call in session.get_calls], [AMYIGO_CAPTCHA_URL, AMYIGO_USER_URL])
        login_url, login_kwargs = session.post_calls[0]
        self.assertEqual(login_url, AMYIGO_LOGIN_URL)
        self.assertEqual(login_kwargs["data"]["VerifyCode"], "A123")
        self.assertEqual(login_kwargs["data"]["act"], "act_login")
        self.assertEqual(login_kwargs["data"]["back_act"], "/user.html")

    def test_query_posts_tracking_number_as_keyword(self):
        session = _FakeSession()

        _query_order_list(session, "800214544761")

        query_url, query_kwargs = session.post_calls[0]
        self.assertEqual(query_url, AMYIGO_USER_URL)
        self.assertEqual(query_kwargs["data"]["act"], "order_list")
        self.assertEqual(query_kwargs["data"]["keyword"], "800214544761")


if __name__ == "__main__":
    unittest.main()
