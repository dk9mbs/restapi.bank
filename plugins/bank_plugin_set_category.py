from bank_lib_categoryrule import CategoryRule

#
# $timer_every_ten_minutes execute after: sets the category of the bank items
#
def execute(context, plugin_context, params, api):
    CategoryRule(api).execute()
