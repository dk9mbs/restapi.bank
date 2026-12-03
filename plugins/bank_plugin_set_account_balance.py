from bank_lib_account_tools import AccountTools

#
# Recalculates the balance of the account of a bank item.
# Not registered in install.sql (see the comment there).
#
def __validate(params):
    if 'data' not in params:
        return False

    return True

def execute(context, plugin_context, params, api):
    if not __validate(params):
        api.log.warning(f"Missings params")
        return

    api.process.set_status_info(f"")

    AccountTools(api).recalc_balance(params['data']['Auftragskonto']['value'])

    api.process.set_status_info(f"Ready!")
