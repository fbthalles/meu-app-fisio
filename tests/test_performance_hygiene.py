"""Tests for granular Firestore cache invalidation, lazy PDF imports, and repo hygiene."""
import ast
import unittest
from pathlib import Path
from clinical_source import ROOT, execute, tree


class _FakeCachedFn:
    def __init__(self):
        self.cleared = []

    def clear(self, *args):
        self.cleared.append(args)


def _load_invalidar_cache():
    nodes = [
        n for n in tree("firebase_client.py").body
        if isinstance(n, ast.FunctionDef) and n.name == "invalidar_cache"
    ]
    assert len(nodes) == 1
    col_cache = _FakeCachedFn()
    pac_cache = _FakeCachedFn()
    tracked = {"Evolucao": {"Ficticio A", "Ficticio B"}, "Avaliacao_Inicial": {"Ficticio A"}}
    ns = {
        "_ler_colecao_cached": col_cache,
        "_ler_paciente_cached": pac_cache,
        "_pacientes_em_cache": tracked,
    }
    execute(nodes, ns, "firebase_client.py")
    return ns["invalidar_cache"], col_cache, pac_cache, tracked


class PerformanceAndHygieneTests(unittest.TestCase):
    def test_invalidar_cache_by_collection_and_patient_is_granular(self):
        invalidar, col_cache, pac_cache, tracked = _load_invalidar_cache()
        invalidar("Evolucao", "Ficticio A")
        self.assertEqual(col_cache.cleared, [("Evolucao",)])
        self.assertEqual(pac_cache.cleared, [("Evolucao", "Ficticio A")])
        self.assertEqual(tracked["Evolucao"], {"Ficticio B"})
        self.assertEqual(tracked["Avaliacao_Inicial"], {"Ficticio A"})

    def test_invalidar_cache_by_collection_preserves_other_collections(self):
        invalidar, col_cache, pac_cache, tracked = _load_invalidar_cache()
        invalidar("Evolucao")
        self.assertEqual(col_cache.cleared, [("Evolucao",)])
        self.assertEqual(set(pac_cache.cleared), {("Evolucao", "Ficticio A"), ("Evolucao", "Ficticio B")})
        self.assertNotIn("Evolucao", tracked)
        self.assertEqual(tracked["Avaliacao_Inicial"], {"Ficticio A"})

    def test_invalidar_cache_none_clears_everything(self):
        invalidar, col_cache, pac_cache, tracked = _load_invalidar_cache()
        invalidar(None)
        self.assertEqual(col_cache.cleared, [()])
        self.assertEqual(pac_cache.cleared, [()])
        self.assertEqual(tracked, {})

    def test_no_eager_heavy_pdf_or_chart_imports_at_module_top_level(self):
        forbidden = {
            "modulo_avaliacao.py": {"matplotlib", "fpdf", "PIL"},
            "modulo_painel.py": {"matplotlib", "fpdf", "modulo_avaliacao"},
            "pdf_laudo.py": {"matplotlib", "fpdf"},
        }
        for filename, banned in forbidden.items():
            for node in tree(filename).body:
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top = alias.name.split(".")[0]
                        self.assertNotIn(top, banned, f"{filename} imports {top} eagerly")
                elif isinstance(node, ast.ImportFrom) and node.module:
                    top = node.module.split(".")[0]
                    self.assertNotIn(top, banned, f"{filename} imports {top} eagerly")

    def test_gerar_pdf_somente_avaliacao_generates_valid_pdf_with_versioned_proms(self):
        nodes = [
            n for n in tree("modulo_avaliacao.py").body
            if isinstance(n, ast.FunctionDef)
            and n.name in ("_limpar_latin1", "_limpar_texto_pdf", "gerar_pdf_somente_avaliacao")
        ]
        ns = {"io": __import__("io")}
        execute(nodes, ns, "modulo_avaliacao.py")
        pdf_bytes = ns["gerar_pdf_somente_avaliacao"]({
            "Paciente": "Ficticio QA",
            "Data_Avaliacao": "18/11/2026",
            "Lado_Acometido": "Direito",
            "QP": "Dor anterior no joelho",
            "PROMs_Aplicados": ["KOOS", "LEFS"],
            "KOOS_Pct": 70.0,
            "LEFS_Pct": 75.0,
            "Dinamometria_Dict": {"ext_d": 30, "ext_e": 40, "flex_d": 18, "flex_e": 24},
        })
        self.assertIsInstance(pdf_bytes, bytes)
        self.assertTrue(pdf_bytes.startswith(b"%PDF"))

    def test_dead_views_avaliacao_removed(self):
        self.assertFalse((ROOT / "views" / "avaliacao.py").exists())
