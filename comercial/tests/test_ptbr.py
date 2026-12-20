from django.template import Context, Template
from django.test import SimpleTestCase

from config.ptbr import plural


class PluralPtBrTests(SimpleTestCase):
    def test_zero_e_um_no_singular_dois_ou_mais_no_plural(self):
        self.assertEqual(plural(0, "card", "cards"), "0 card")
        self.assertEqual(plural(1, "card", "cards"), "1 card")
        self.assertEqual(plural(2, "card", "cards"), "2 cards")
        self.assertEqual(plural(1, "oportunidade aberta", "oportunidades abertas"), "1 oportunidade aberta")

    def test_filtro_funciona_em_qualquer_template_sem_load(self):
        t = Template('{{ n|conta:"oportunidade,oportunidades" }}')
        self.assertEqual(t.render(Context({"n": 1})), "1 oportunidade")
        self.assertEqual(t.render(Context({"n": 5})), "5 oportunidades")
        self.assertEqual(Template('{{ n|conta:"colaborador ativo,colaboradores ativos" }}').render(Context({"n": 3})), "3 colaboradores ativos")
