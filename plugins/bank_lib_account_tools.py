import decimal

#
# Helper module (no execute): balance of a bank account.
# Gets the plugin facade api as parameter (restapi docs/plugin-api.md).
#
class AccountTools:
    def __init__(self, api):
        self._api=api
        self._balance=0

    def recalc_balance(self, account_id):
        api=self._api
        fetch=f"""
        <restapi type="select">
            <table name="bank_item" alias="i"/>
            <filter type="and">
                <condition field="account_id" alias="i" operator="=" value="{api.db.escape(account_id)}"/>
            </filter>
            <select>
                <field name="account_id" table_alias="i" alias="account_id" grouping="y"/>
                <field name="betrag" table_alias="i" func="sum" alias="betrag" header="Value (sum)"/>
            </select>
        </restapi>
        """
        rs=api.db.fetchxml(fetch, fetch_mode=0)

        if not rs.get_eof():
            account_activity=rs.get_result()[0]['betrag']
        else:
            account_activity=0

        rs=api.db.by_alias("bank_account", id=account_id, type="select", fetch_mode=0)
        if rs.get_eof():
            raise api.errors.NotFound(f"bank account not found: {account_id}")
        carry_over=decimal.Decimal(rs.get_result()[0]['carry_over'])

        data={"account_activity": account_activity, "balance": decimal.Decimal(account_activity)+decimal.Decimal(carry_over)}
        api.db.by_alias("bank_account", id=account_id, data=data, type="update", fetch_mode=0)

        self._balance=account_activity

        return True
