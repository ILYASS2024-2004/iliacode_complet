"""Tests unitaires du client vLLM."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from brique2_serving.client_vllm import (
    VLLMAuthError,
    VLLMRequestError,
    charger_reglages,
    demander,
    formulaire,
    verifier_refus_sans_cle,
    verifier_sante_vllm,
)


def test_lecture_reglages_json_quatre_types(tmp_path: Path) -> None:
    """Verifie le chargement des quatre profils depuis un JSON temporaire et la prise en compte de leurs valeurs personnalisees."""
    fichier = tmp_path / "reglages.json"
    fichier.write_text(
        json.dumps(
            {
                "fonction": {"temperature": 0.15, "top_p": 0.92},
                "tests": {"temperature": 0.55, "top_p": 0.95},
                "explication": {"temperature": 0.72, "top_p": 0.88},
                "agent_outil": {"temperature": 0.05, "top_p": 0.95},
            }
        ),
        encoding="utf-8",
    )

    reglages = charger_reglages(reglages_path=fichier)
    assert set(reglages.keys()) == {"fonction", "tests", "explication", "agent_outil"}
    assert reglages["fonction"]["temperature"] == pytest.approx(0.15)
    assert reglages["agent_outil"]["temperature"] == pytest.approx(0.05)


def test_formulaire_format_et_guided_json(tmp_path: Path) -> None:
    """Verifie les champs du payload standard et la structure response_format JSON Schema pour agent_outil."""
    schema_agent = {
        "type": "object",
        "properties": {"type": {"type": "string"}, "texte": {"type": "string"}},
        "required": ["type", "texte"],
    }
    msgs = [{"role": "user", "content": "Analyse la fonction."}]

    reglages_actifs = charger_reglages()
    payload_simple = formulaire(msgs, type_demande="fonction")
    assert payload_simple["messages"] == msgs
    assert payload_simple["temperature"] == pytest.approx(reglages_actifs["fonction"]["temperature"])
    assert payload_simple["top_p"] == pytest.approx(reglages_actifs["fonction"]["top_p"])
    assert "response_format" not in payload_simple

    payload_json = formulaire(msgs, type_demande="agent_outil", schema_json=schema_agent)
    assert payload_json["temperature"] == pytest.approx(reglages_actifs["agent_outil"]["temperature"])
    assert payload_json["response_format"]["type"] == "json_schema"
    assert payload_json["response_format"]["json_schema"]["schema"] == schema_agent


def test_formulaire_type_demande_inconnu() -> None:
    """Verifie qu un type de demande inconnu est rejete avec ValueError."""
    with pytest.raises(ValueError):
        formulaire([{"role": "user", "content": "test"}], type_demande="inconnu")


# Mock client/transport réseau pour tester les fonctions
# Les tests avec le vrai serveur en utilisant ces fonctions sont dans l'étape 6 de launch_vllm.ipynb
def _creer_mock_client(cle_attendue: str = "secret-iliacode-2026") -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        auth = request.headers.get("Authorization")
        if auth != f"Bearer {cle_attendue}":
            return httpx.Response(401, json={"error": "Unauthorized"})

        body = json.loads(request.content.decode("utf-8"))
        if body.get("stream"):
            sse = (
                'data: {"choices":[{"delta":{"content":"Bonjour "}}]}\n\n'
                'data: {"choices":[{"delta":{"content":"ILIACode!"}}]}\n\n'
                "data: [DONE]\n\n"
            )
            return httpx.Response(200, content=sse.encode("utf-8"), headers={"content-type": "text/event-stream"})

        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"role": "assistant", "content": "Reponse valide vLLM"}}],
                "usage": {"prompt_tokens": 12, "completion_tokens": 4},
            },
        )

    # httpx.MockTransport : simulent le serveur et ne contactent pas vLLM
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_demander_convertit_401_simule_en_auth_error() -> None:
    """Test unitaire : verifie qu'une reponse HTTP 401 simulee devient VLLMAuthError."""
    with _creer_mock_client() as mock_client:
        with pytest.raises(VLLMAuthError):
            demander(
                messages=[{"role": "user", "content": "Salut"}],
                type_demande="explication",
                url_vllm="http://mock-vllm.local/v1",
                api_key="",
                client=mock_client,
            )


def test_demander_authentifie_normal_et_streaming() -> None:
    """Verifie le texte complet en mode normal et les fragments attendus en mode SSE."""
    with _creer_mock_client("cle-valide") as mock_client:
        texte = demander(
            messages=[{"role": "user", "content": "Explique GPTQ"}],
            type_demande="explication",
            url_vllm="http://mock-vllm.local/v1",
            api_key="cle-valide",
            stream=False,
            client=mock_client,
        )
        assert texte == "Reponse valide vLLM"

        flux = demander(
            messages=[{"role": "user", "content": "Stream test"}],
            type_demande="explication",
            url_vllm="http://mock-vllm.local/v1",
            api_key="cle-valide",
            stream=True,
            client=mock_client,
        )
        assert "".join(list(flux)) == "Bonjour ILIACode!"


def test_verifier_sante_vllm_interroge_models_avec_cle(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verifie l'URL et l'authentification de /v1/models ainsi que le JSON retourne."""
    requetes: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requetes.append(request)
        return httpx.Response(200, json={"data": [{"id": "modele-test"}]})

    client_original = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kwargs: client_original(
        transport=httpx.MockTransport(handler), timeout=kwargs.get("timeout")
    ))
    resultat = verifier_sante_vllm(
        url_vllm="http://mock-vllm.local/v1/",
        api_key="cle-valide",
        timeout=3.0,
    )

    assert resultat == {"data": [{"id": "modele-test"}]}
    assert len(requetes) == 1
    assert str(requetes[0].url) == "http://mock-vllm.local/v1/models"
    assert requetes[0].headers["Authorization"] == "Bearer cle-valide"


def test_verifier_sante_vllm_leve_auth_error_sur_401(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verifie qu'un refus d'authentification de /v1/models devient VLLMAuthError."""
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "Unauthorized"})

    client_original = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kwargs: client_original(
        transport=httpx.MockTransport(handler), timeout=kwargs.get("timeout")
    ))
    with pytest.raises(VLLMAuthError):
        verifier_sante_vllm(url_vllm="http://mock-vllm.local", api_key="cle-invalide")


def test_verifier_sante_vllm_propage_les_autres_erreurs_http(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verifie qu'une erreur HTTP autre que 401 reste une httpx.HTTPStatusError."""
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"error": "Unavailable"})

    client_original = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kwargs: client_original(
        transport=httpx.MockTransport(handler), timeout=kwargs.get("timeout")
    ))
    with pytest.raises(httpx.HTTPStatusError):
        verifier_sante_vllm(url_vllm="http://mock-vllm.local/v1", api_key="cle-valide")


@pytest.mark.parametrize(
    ("status_code", "attendu"),
    [(401, True), (200, False), (403, False)],
)
def test_verifier_refus_sans_cle(
    monkeypatch: pytest.MonkeyPatch, status_code: int, attendu: bool
) -> None:
    """Verifie que le contrôle renvoie True uniquement si le serveur répond 401 sans en-tête Authorization."""
    requetes: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requetes.append(request)
        return httpx.Response(status_code)

    client_original = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kwargs: client_original(
        transport=httpx.MockTransport(handler), timeout=kwargs.get("timeout")
    ))

    assert verifier_refus_sans_cle(url_vllm="http://mock-vllm.local/v1/") is attendu
    assert len(requetes) == 1
    assert str(requetes[0].url) == "http://mock-vllm.local/v1/models"
    assert "Authorization" not in requetes[0].headers


def test_demander_erreurs_http_500_choices_vide_et_surcharges_formulaire() -> None:
    """Verifie VLLMRequestError sur HTTP 500 ou reponse sans choices, et les surcharges de formulaire()."""
    payload = formulaire(
        [{"role": "user", "content": "Test"}],
        type_demande="tests",
        temperature=0.33,
        top_p=0.85,
        max_tokens=111,
        stream=True,
    )
    assert payload["temperature"] == pytest.approx(0.33)
    assert payload["top_p"] == pytest.approx(0.85)
    assert payload["max_tokens"] == 111
    assert payload["stream"] is True

    with httpx.Client(transport=httpx.MockTransport(lambda _r: httpx.Response(500, text="Internal Error"))) as c500:
        with pytest.raises(VLLMRequestError, match="HTTP 500"):
            demander(
                [{"role": "user", "content": "boom"}],
                url_vllm="http://mock-vllm.local/v1",
                api_key="ok",
                client=c500,
            )

    with httpx.Client(transport=httpx.MockTransport(lambda _r: httpx.Response(200, json={"choices": []}))) as c_empty:
        with pytest.raises(VLLMRequestError, match="choices"):
            demander(
                [{"role": "user", "content": "vide"}],
                url_vllm="http://mock-vllm.local/v1",
                api_key="ok",
                client=c_empty,
            )