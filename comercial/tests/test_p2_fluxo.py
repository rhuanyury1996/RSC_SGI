from decimal import Decimal

from django.core.exceptions import ValidationError
from django.urls import reverse

from comercial.models import AtividadeComercial, AvisoFaturamento, ParametroComercial
from comercial.services import fluxo
from comercial.services import oportunidades as svc
from comercial.services import propostas as ps

from .test_fase1 import Base


class FluxoTests(Base):
    def test_aprovacao_do_gestor_antes_de_enviar(self):
        o = self.opp(resp=self.vend)
        p = ps.abrir(o, tipo="ST", autor=self.vend)
        ps.mudar_status(p, "emitida")
        self.assertEqual(p.pasta, f"Comercial/Propostas/{p.ano}/{o.empresa.nome_curto or o.empresa.nome}/{p.codigo}")
        par = ParametroComercial.atual()
        par.exige_aprovacao_proposta = True
        par.save()
        with self.assertRaises(ValidationError):
            ps.mudar_status(p, "enviada", autor=self.vend, gestor=False)
        ps.mudar_status(p, "aprovacao", autor=self.vend, gestor=False)
        with self.assertRaises(ValidationError):
            ps.mudar_status(p, "enviada", autor=self.vend, gestor=False)
        ps.mudar_status(p, "enviada", autor=self.gestor, gestor=True)
        p.refresh_from_db()
        self.assertEqual((p.status, p.aprovada_por), ("enviada", self.gestor))

    def test_prefixos_os_e_entrega(self):
        o = self.opp(resp=self.vend)
        p = ps.abrir(o, tipo="ST", autor=self.vend)
        titulo = p.titulo
        o.refresh_from_db()
        svc.mover_etapa(o, self.etapa["Ganha"], autor=self.vend, valor_final=Decimal("500"))
        p.refresh_from_db()
        self.assertEqual(p.titulo, "F - " + titulo)
        os = o.ordem_servico
        self.assertTrue(os.numero.startswith("OS-"))
        self.client.force_login(self.vend_u)
        self.assertTrue(self.client.post(reverse("central_oportunidade_entrega", args=[o.pk])).json()["ok"])
        self.assertTrue(AvisoFaturamento.objects.filter(oportunidade=o).exists())
        self.assertEqual(AtividadeComercial.objects.filter(oportunidade=o, status="a_fazer").count(), 3)
        os.refresh_from_db()
        with self.assertRaises(ValidationError):
            fluxo.concluir_entrega(os)
        svc.mover_etapa(o, self.etapa["Prospecção"], autor=self.vend, proxima_acao="x", proxima_acao_data=o.previsao_fechamento)
        p.refresh_from_db()
        self.assertEqual(p.titulo, titulo)  # reabrir tira o prefixo
