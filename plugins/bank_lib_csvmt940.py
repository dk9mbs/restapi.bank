import hashlib
import re
import decimal

#
# Helper module (no execute): reads a CSV-MT940 export of the bank.
# api is handed over to the callbacks fn_line(api, line) and fn_unique(api, line).
#
class CSVMT940Reader:
    def __init__(self, api, content):
        self._lines=[]
        self._titles=[]
        self._count=0
        self._content=content
        self._api=api

    def read(self, fn_line, fn_unique=None):
        content=self._content
        content=content.split('\n')

        titles=content[0]

        for title in titles.split(';'):
            if title!='' and title !='\n':
                self._titles.append(title.replace('/','_').replace('\"',''))

        y=1
        while y<len(content):
            tmp=content[y].rstrip('\r')
            y+=1
            if tmp=='':
                break

            tmp=tmp.split(';')
            if tmp[0]!='':
                line={}
                for x in range(len(self._titles)):
                    line[self._titles[x]]=str(tmp[x]).strip().replace('\"','')

                line['Betrag']=decimal.Decimal(str(line['Betrag']).replace(',','.'))

                line['Buchungstag']=f"20{str(line['Buchungstag'])[6:8]}-{str(line['Buchungstag'])[3:5]}-{str(line['Buchungstag'])[0:2]}"
                line['Valutadatum']=f"20{str(line['Valutadatum'])[6:8]}-{str(line['Valutadatum'])[3:5]}-{str(line['Valutadatum'])[0:2]}"
                line['Buchungstag']=str(line['Buchungstag']).replace("02-29", "02-28")
                line['Valutadatum']=str(line['Valutadatum']).replace("02-29", "02-28")

                whitelist=['AUFTRAGSKONTO', 'BUCHUNGSTAG', 'VALUTADATUM', 'BUCHUNGSTEXT', 'VERWENDUNGSZWECK', 'BEGUENSTIGTER_ZAHLUNGSPFLICHTIGER', 'KONTONUMMER', 'BLZ', 'BETRAG', 'WAEHRUNG', 'INFO', 'ACCOUNT_ID']
                blacklist=['KATEGORIE']
                numericlist=['BETRAG']

                if fn_unique!=None:
                    fn_unique(self._api, line)

                unique=""
                for key, value in line.items():
                    if key.upper() in whitelist:
                        if not key.upper() in blacklist:
                            if key.upper() in numericlist:
                                replaced_val="{:.2f}".format(value)
                            else:
                                replaced_val=re.sub(r"[^a-zA-Z0-9]","",str(value))

                            unique=f"{unique}{replaced_val};"

                line['id']=hashlib.sha256(bytearray(unique,'UTF-8')).hexdigest()
                line['id_raw']=unique
                fn_line(self._api, line)
                self._count+=1

