#
# Helper module (no execute): sets the category of the bank items
# from the rules in bank_item_category_rule.
# Gets the plugin facade api as parameter (restapi docs/plugin-api.md).
#
class CategoryRule(object):
    def __init__(self, api):
        self._api=api

    def execute(self):
        api=self._api

        fetch=f"""
        <restapi type="select">
            <table name="bank_item_category_rule" alias="r"/>
            <select>
            <field name="id" table_alias="r"/>
            <field name="name" table_alias="r"/>
            <field name="field" table_alias="r"/>
            <field name="operator" table_alias="r"/>
            <field name="value" table_alias="r"/>
            <field name="category_id" table_alias="r"/>
            </select>
        </restapi>
        """
        rs=api.db.fetchxml(fetch, run_as_system=True, fetch_mode=0)

        for category in rs.get_result():
            fetch=f"""
            <restapi type="update">
                <table name="bank_item"/>
                <fields>
                    <field name="category_id" value="{api.db.escape(category['category_id'])}"/>
                </fields>
                <filter type="and">
                    <condition field="{api.db.escape(category['field'])}" value="{api.db.escape(category['value'])}" operator="{api.db.escape(category['operator'])}"/>
                </filter>
            </restapi>
            """
            api.db.fetchxml(fetch, run_as_system=True, fetch_mode=0)

        rs.close()
