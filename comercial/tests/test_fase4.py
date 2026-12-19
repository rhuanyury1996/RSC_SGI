from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from comercial.models import ContadorProposta
from comercial.services import propostas as svc
from comercial.tests.test_fase1 import Base


class NumeracaoTests(Base):
    def test_formato_do_titulo_e_sequencia_do_ano(self):
        o = self.opp(resp=self.vend)
        p1 = svc.abrir(o, tipo="ST", servico="Classificação de áreas", hoje=date(2026, 12, 19))
        self.assertEqual(p1.codigo, "26.12.19ST-001")
        self.assertEqual(p1.titulo, "26.12.19ST-001 - Acme (Curitiba-PR) - Classificação de áreas")
        p2 = svc.abrir(self.opp(resp=self.vend), tipo="RV", hoje=date(2026, 12, 20))
        self.assertEqual(p2.codigo, "26.12.20RV-002")  # contador único entre os tipos
        p3 = svc.abrir(self.opp(resp=self.vend), tipo="TC", hoje=date(2027, 1, 4))
        self.assertEqual(p3.codigo, "27.01.04TC-001")  # reinicia no ano novo

    def test_previa_nao_reserva_e_bate_com_o_numero_aberto(self):
        o = self.opp(resp=self.vend)
        antes = svc.previa(o, "ST", "X", hoje=date(2026, 5, 2))
        self.assertFalse(ContadorProposta.objects.filter(ano=2026).exists())
        self.assertEqual(svc.abrir(o, tipo="ST", servico="X", hoje=date(2026, 5, 2)).titulo, antes)

    def test_cidade_ausente_e_nome_curto(self):
        self.empresa.cidade, self.empresa.nome_curto = "", "Acme SA"
        self.empresa.save()
        p = svc.abrir(self.opp(resp=self.vend), tipo="SC", servico="Visita", hoje=date(2026, 1, 2))
        self.assertEqual(p.titulo, "26.01.02SC-001 - Acme SA (PR) - Visita")

    def test_nome_de_arquivo_troca_caracteres_invalidos(self):
        self.assertEqual(svc.nome_de_arquivo('a/b\\c:d*e?"f<g>h|i'), "a-b-c-d-e--f-g-h-i")

    def test_abrir_move_para_solicitada_e_nunca_volta(self):
        o = self.opp(resp=self.vend)
        svc.abrir(o, tipo="ST")
        o.refresh_from_db()
        self.assertEqual(o.etapa.nome, "Proposta solicitada")
        o2 = self.opp(etapa="Follow-up", resp=self.vend)
        svc.abrir(o2, tipo="ST")
        o2.refresh_from_db()
        self.assertEqual(o2.etapa.nome, "Follow-up")

    def test_nao_abre_em_oportunidade_fechada_nem_tipo_invalido(self):
        with self.assertRaises(ValidationError):
            svc.abrir(self.opp(resp=self.vend), tipo="XX")
        ganha = self.opp(etapa="Ganha", resp=self.vend, valor_final=Decimal("10"))
        with self.assertRaises(ValidationError):
            svc.abrir(ganha, tipo="ST")

    def test_tipo_sugerido_pelo_produto(self):
        o = self.opp(resp=self.vend, carteira=self.gexcon)
        o.produto = self.gexcon.produtos.first()
        self.assertEqual(svc.tipo_sugerido(o), "TC")
        o.produto = None
        self.assertEqual(svc.tipo_sugerido(o), "ST")


class StatusTests(Base):
    def proposta(self, **kw):
        p = svc.abrir(self.opp(resp=self.vend, **kw), tipo="ST")
        return p

    def test_fluxo_enviada_aceita_vai_para_ganha_com_valor_final(self):
        p = self.proposta()
        svc.mudar_status(p, "emitida")
        svc.mudar_status(p, "enviada")
        p.oportunidade.refresh_from_db()
        self.assertEqual(p.oportunidade.etapa.nome, "Proposta enviada")
        with self.assertRaises(ValidationError):  # ganha exige o valor final
            svc.mudar_status(p, "aceita")
        svc.mudar_status(p, "aceita", valor_final=Decimal("900"))
        p.oportunidade.refresh_from_db()
        self.assertEqual((p.oportunidade.etapa.nome, p.oportunidade.valor_final), ("Ganha", Decimal("900.00")))

    def test_recusada_exige_motivo(self):
        p = self.proposta()
        for s in ("emitida", "enviada"):
            svc.mudar_status(p, s)
        with self.assertRaises(ValidationError):
            svc.mudar_status(p, "recusada")
        svc.mudar_status(p, "recusada", motivo_perda="preco")
        p.oportunidade.refresh_from_db()
        self.assertEqual(p.oportunidade.etapa.nome, "Perdida")

    def test_transicao_invalida_e_cancelada_mantem_o_numero(self):
        p = self.proposta()
        with self.assertRaises(ValidationError):
            svc.mudar_status(p, "aceita")
        svc.mudar_status(p, "cancelada")
        outra = self.proposta()
        self.assertEqual(outra.sequencial_ano, p.sequencial_ano + 1)

    def test_anexo_valida_extensao_e_tamanho(self):
        p = self.proposta()
        with self.assertRaises(ValidationError):
            svc.anexar(p, SimpleUploadedFile("a.exe", b"x"))
        with self.assertRaises(ValidationError):
            svc.anexar(p, SimpleUploadedFile("a.pdf", b"x" * (svc.LIMITE_ANEXO + 1)))
        svc.anexar(p, SimpleUploadedFile("minha/proposta.pdf", b"%PDF"))
        p.refresh_from_db()
        self.assertEqual((p.nome_arquivo, bytes(p.arquivo)), ("proposta.pdf", b"%PDF"))


class TelasPropostaTests(Base):
    def test_previa_abrir_e_permissao(self):
        meu, alheio = self.opp(resp=self.vend), self.opp(resp=self.outro)
        self.client.force_login(self.vend_u)
        r = self.client.get(reverse("central_proposta_previa"), {"oportunidade": meu.pk})
        self.assertEqual(r.json()["tipo"], "ST")
        self.assertTrue(self.client.post(reverse("central_proposta_abrir"), {"oportunidade": meu.pk, "tipo": "ST", "servico": "Teste"}).json()["ok"])
        self.assertEqual(self.client.post(reverse("central_proposta_abrir"), {"oportunidade": alheio.pk, "tipo": "ST"}).status_code, 403)
        self.assertEqual(self.client.post(reverse("central_proposta_abrir"), {"oportunidade": meu.pk, "tipo": ""}).status_code, 400)

    def test_lista_status_anexo_e_download(self):
        o = self.opp(resp=self.vend)
        p = svc.abrir(o, tipo="ST", servico="S")
        self.client.force_login(self.vend_u)
        self.assertContains(self.client.get(reverse("central_propostas")), p.codigo)
        self.assertTrue(self.client.post(reverse("central_proposta_status", args=[p.pk]), {"status": "emitida"}).json()["ok"])
        arq = SimpleUploadedFile("p.pdf", b"%PDF")
        self.assertTrue(self.client.post(reverse("central_proposta_anexar", args=[p.pk]), {"arquivo": arq}).json()["ok"])
        d = self.client.get(reverse("central_proposta_download", args=[p.pk]))
        self.assertEqual((d.status_code, d.content), (200, b"%PDF"))
        self.client.force_login(self.outro_u)  # outro vendedor lê, mas não altera
        self.assertEqual(self.client.post(reverse("central_proposta_status", args=[p.pk]), {"status": "enviada"}).status_code, 403)
        self.client.force_login(self.fora_u)
        self.assertEqual(self.client.get(reverse("central_propostas")).status_code, 403)

    def test_gaveta_mostra_propostas(self):
        o = self.opp(resp=self.vend)
        p = svc.abrir(o, tipo="ST")
        self.client.force_login(self.vend_u)
        self.assertContains(self.client.get(reverse("central_gaveta", args=[o.pk])), p.codigo)

