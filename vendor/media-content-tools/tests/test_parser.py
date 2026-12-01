
# TODO: Deprecate this?

"""
from unittest import TestCase

import os

from media_content_tools import parser


class TestParser(TestCase):
    article_id = '0A0A'
    with open(os.path.join(os.path.dirname(__file__), 'resources/articles/{}.json'.format(article_id))) as f:
            parsed = parser.load(f)

    def test_id(self):
        expected_id = '0A0A'
        self.assertEqual(self.parsed.id, expected_id)

    def test_lifetime(self):
        expected_lifetime = 1
        self.assertEqual(self.parsed.lifetime, expected_lifetime)

    def test_newsvalue(self):
        expected_newsvalue = 1
        self.assertEqual(self.parsed.newsvalue, expected_newsvalue)

    def test_section(self):
        expected_section = 'cc504b54-5975-4c40-9c2d-309737e62f49'
        self.assertEqual(self.parsed.section, expected_section)

    def test_tags(self):
        expected_tags = []
        self.assertListEqual(self.parsed.tags, expected_tags)

    def test_empty(self):
        print(self.parsed)

    def test_content(self):
        expected_content = [
            'Den «stripete» lensmannen ba oss gå hjem og ta det med ro',
            'Bjarne Fenn skulle på sesjon på Smestad 9. april, men det satte invasjonen en stopper for.',
            'Bjarne Fenn, 94 år, Oslo',
            'april 1940 bodde jeg på Nesodden og skulle på sesjon, militær innrullering, på Smestad i Oslo. '
            'Tok dampbåten fra Presteskjær brygge i Bunnefjroden, men da vi var kommet inn til Hellvik begynte '
            'det å skje noe. Det kom flere fly sørfra, og luftvernkanoner på Grefsenkollen begynte å skyte. '
            'Det blev litt panikk ombord, kvinnfolk skrek og kapteinen snudde og kjørte oss inn til Hellvik brygge,',
            'En skolekamerat av meg skulle også på samme sesjon, og nå som vi ikke kom dit, gikk vi til '
            'rodeforstanderen — lensmannen på Nesodden - og spurte hva vi skulle gjøre. '
            'Han var vestlending, og såkalt stripete som de som lystret Quislings ordre, og '
            'svarte oss: «De må gå heim og ta det med ro.»',
            'Krag-riflene måtte vi for all del ikke bruke',
            'Vi hadde fått litt frivillig militæropplæring av en gammel oberst, og fått utlevert Krag-rifler. '
            'De måtte vi levere inn igjen fortest mulig og for all del ikke finne på å bruke. Men det var visst en '
            'av gutta i Flaskebekk som skjøt etter ett av de store tyske transportflyene i Oslofjorden i lav høide.',
            'Jeg jobbet i Oslo, men kom ikke på jobben på tre dager på grunn av 10. april - panikkdagen. Rykter gikk. '
            'Engelske fly skulle bombe Oslos industri sønder i grus. Allslags kjøretøier blev tatt i bruk, og mange '
            'visste ikke hvor de var når de blev satt av. Men de strevde seg til fots opp i Nordmarka. En kjenning av '
            'meg på Nesodden hadde gått hjem den 4-5 mil lange veien rundt Bunnefjorden.',
            'Jeg husker også hvad jeg så fra båtdekket på vei til byen. Den tyske Heinkel-bombemaskinen inne over '
            'Svartskog omtrent. Men den var ikke alene. Over den kom det en av de nye Gloster Gladiator-jagerne. '
            'Den virvlet over og under tyskeren og fikk fulltreff. '
            'Han falt ned i Frogn, og en velkjent flyger klarte det, Ole Reistad.'
        ]
        self.assertListEqual(self.parsed.content, expected_content)
"""
