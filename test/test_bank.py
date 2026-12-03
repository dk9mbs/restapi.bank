import os
import tempfile
import unittest
from decimal import Decimal as D

from config import CONFIG
from core.appinfo import AppInfo
from core.context import ContextProxy
from core.plugin import Plugin, call_plugin
from core.setting import Setting
from core.exceptions import RestApiNotFound
from services.plugin_api import PluginApi

import bank_plugin_import_csvmt940
import bank_plugin_set_account_balance
import bank_plugin_set_category
from bank_lib_account_tools import AccountTools
from bank_lib_categoryrule import CategoryRule

ACCOUNT="TPA0000000001"
UNKNOWN_ACCOUNT="TPA0000000099"
CATEGORY="TPA_TEST"
PAYEE="TPA Testempfaenger"

TITLES='"Auftragskonto";"Buchungstag";"Valutadatum";"Buchungstext";"Verwendungszweck";"Beguenstigter/Zahlungspflichtiger";"Kontonummer";"BLZ";"Betrag";"Waehrung";"Info"'

def _line(account, day, text, amount, info="Umsatz gebucht", payee=PAYEE):
    return f'"{account}";"{day}";"{day}";"LASTSCHRIFT";"{text}";"{payee}";"DE00TPA";"TPABLZ";"{amount}";"EUR";"{info}"'

#
# restapi.bank plugins in the new form (restapi docs/plugin-api.md, stage 4).
# Works with an own test account and category, the import also recalculates
# the other accounts and applies all category rules (as before).
#
class TestBank(unittest.TestCase):
    def setUp(self):
        AppInfo.init(__name__, CONFIG['default'])
        Plugin.register_api(PluginApi)
        session_id=AppInfo.login("root","password")
        self.context=AppInfo.create_context(session_id)
        self.api=Plugin.create_api(self.context, ContextProxy(self.context), {}, __name__)
        self._cleanup()
        self.api.db.by_alias("bank_item_category", data={"id": CATEGORY, "name": CATEGORY}, type="insert", run_as_system=True)
        self.api.db.by_alias("bank_account", data={"id": ACCOUNT, "name": ACCOUNT, "carry_over": "100.00"}, type="insert", run_as_system=True)
        self.api.db.by_alias("bank_item_category_rule", data={"name": "tpa", "field": "beguenstigter_zahlungspflichtiger",
            "operator": "=", "value": PAYEE, "category_id": CATEGORY}, type="insert", run_as_system=True)
        self.files=[]

    def tearDown(self):
        for f in self.files:
            if os.path.exists(f):
                os.remove(f)
        self._cleanup()
        AppInfo.save_context(self.context, True)
        AppInfo.logoff(self.context)

    def _delete(self, table, field, value, operator="="):
        self.api.db.fetchxml(f"""<restapi type="delete"><table name="{table}"/>
            <filter><condition field="{field}" value="{self.api.db.escape(value)}" operator="{operator}"/></filter></restapi>""", run_as_system=True)

    def _cleanup(self):
        self._delete("bank_item", "account_id", "TPA%", "like")
        self._delete("bank_account_mapping", "id", "TPA%", "like")
        self._delete("bank_item_category_rule", "category_id", CATEGORY)
        self._delete("bank_account", "id", ACCOUNT)
        self._delete("bank_item_category", "id", CATEGORY)

    def _items(self):
        return self.api.db.fetchxml(f"""<restapi type="select"><table name="bank_item"/>
            <filter><condition field="account_id" value="{ACCOUNT}"/></filter></restapi>""").get_result()

    def _account(self):
        return self.api.db.by_alias("bank_account", id=ACCOUNT, fetch_mode=1).get_result()

    def _upload(self, lines):
        folder=Setting.get_value(self.context, 'upload.file.path', '/tmp/')
        with tempfile.NamedTemporaryFile("wb", dir=folder, prefix="restapi_tpa_", suffix=".csv", delete=False) as f:
            f.write(("\n".join([TITLES]+lines)+"\n").encode("cp1252"))
        self.files.append(f.name)
        return f.name

    def _import(self, lines):
        params={"data": {"file_full_name": self._upload(lines), "format": "csvmt940"}}
        call_plugin(bank_plugin_import_csvmt940.execute, self.context, {"process_id": "test"}, params)

    def test_import(self):
        lines=[_line(ACCOUNT, "01.12.26", "Miete Dezember", "-12,34"),
            _line(ACCOUNT, "02.12.26", "Gutschrift Müller", "50,00", payee="TPA Andere"),
            _line(ACCOUNT, "03.12.26", "vorgemerkt", "-1,00", info="Umsatz vorgemerkt")]
        self._import(lines)

        items=sorted(self._items(), key=lambda i: D(i['betrag']))
        self.assertEqual([D(i['betrag']) for i in items], [D("-12.34"), D("50.00")])
        self.assertEqual(items[0]['category_id'], CATEGORY)
        self.assertIn("Müller", items[1]['verwendungszweck'])

        account=self._account()
        self.assertEqual(D(account['account_activity']), D("37.66"))
        self.assertEqual(D(account['balance']), D("137.66"))

        # the same lines again: nothing new
        self._import(lines)
        self.assertEqual(len(self._items()), 2)

    def test_import_unknown_account(self):
        with self.assertRaises(RestApiNotFound):
            self._import([_line(UNKNOWN_ACCOUNT, "01.12.26", "x", "-1,00")])

    def test_import_missing_params(self):
        call_plugin(bank_plugin_import_csvmt940.execute, self.context, {"process_id": "test"}, {"data": {}})

    def test_set_account_balance(self):
        self.api.db.by_alias("bank_item", data={"id": "tpa1", "account_id": ACCOUNT, "betrag": "-20.00"}, type="insert", run_as_system=True)
        call_plugin(bank_plugin_set_account_balance.execute, self.context, {"process_id": "test"},
            {"data": {"Auftragskonto": {"value": ACCOUNT}}})
        self.assertEqual(D(self._account()['balance']), D("80.00"))

        with self.assertRaises(RestApiNotFound):
            AccountTools(self.api).recalc_balance(UNKNOWN_ACCOUNT)

    def test_set_category(self):
        self.api.db.by_alias("bank_item", data={"id": "tpa2", "account_id": ACCOUNT, "betrag": "-1.00",
            "beguenstigter_zahlungspflichtiger": PAYEE}, type="insert", run_as_system=True)
        call_plugin(bank_plugin_set_category.execute, self.context, {}, {})
        self.assertEqual(self._items()[0]['category_id'], CATEGORY)

    def test_category_rule_value_escaped(self):
        self.api.db.by_alias("bank_item_category_rule", data={"name": "tpa quote", "field": "verwendungszweck",
            "operator": "=", "value": 'a"<b', "category_id": CATEGORY}, type="insert", run_as_system=True)
        self.api.db.by_alias("bank_item", data={"id": "tpa3", "account_id": ACCOUNT, "betrag": "-1.00",
            "verwendungszweck": 'a"<b'}, type="insert", run_as_system=True)
        CategoryRule(self.api).execute()
        self.assertEqual(self._items()[0]['category_id'], CATEGORY)

if __name__ == '__main__':
    unittest.main()
