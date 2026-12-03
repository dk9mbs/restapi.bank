from bank_lib_csvmt940 import CSVMT940Reader
from bank_lib_account_tools import AccountTools
from bank_lib_categoryrule import CategoryRule

#
# textfileimport2_csvmt940 post before (/api/v1.0/import/csvmt940):
# imports the bank items of a CSV-MT940 file, then recalculates the
# balance of all accounts and sets the categories.
#
def __validate(params):
    if 'data' not in params:
        return False

    if 'file_full_name' not in params['data']:
        return False

    return True


def fn_line(api, line_json):
    if line_json['Info']!="Umsatz gebucht":
        return

    api.process.set_status_info(f"{line_json['Verwendungszweck']}")

    rs=api.db.by_alias("bank_item", id=line_json['id'], type="select", fetch_mode=0)
    if rs.get_eof()!=True:
        return

    rs_account=api.db.by_alias("bank_account", id=line_json['account_id'], type="select", fetch_mode=0)
    if rs_account.get_eof():
        raise api.errors.NotFound(f"bank account not found: {line_json['account_id']} (bank_account_mapping)")

    if rs_account.get_result()[0]['is_creditcard']==-1:
        line_json['main_id'] = line_json['Kontonummer']

    api.db.by_alias("bank_item", id=line_json['id'], data=line_json, type="insert", fetch_mode=0)

def fn_unique(api, line_json):
    rs=api.db.by_alias("bank_account_mapping", id=line_json['Auftragskonto'], type="select", fetch_mode=0)
    if rs.get_eof():
        data={"id":line_json['Auftragskonto'], "map_to": line_json['Auftragskonto']}
        api.db.by_alias("bank_account_mapping", data=data, type="insert", fetch_mode=0)
        line_json['account_id']=line_json['Auftragskonto']
    else:
        line_json['account_id']=rs.get_result()[0]['map_to']


def recalc_all_accounts(api):
    fetch=f"""
    <restapi type="select">
        <table name="bank_account" alias="i"/>
        <select>
            <field name="id" table_alias="i"/>
        </select>
    </restapi>
    """
    rs=api.db.fetchxml(fetch, fetch_mode=0)

    for account in rs.get_result():
        api.process.set_status_info(f"recalc_account {account['id']}")
        AccountTools(api).recalc_balance(account['id'])


def execute(context, plugin_context, params, api):
    if not __validate(params):
        api.log.warning(f"Missings params")
        return

    content=api.file.read_upload(params['data']['file_full_name'])

    fr=CSVMT940Reader(api, content)
    fr.read(fn_line, fn_unique)

    recalc_all_accounts(api)

    CategoryRule(api).execute()

    api.process.set_status_info(f"Ready!")
