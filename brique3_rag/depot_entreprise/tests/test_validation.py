import pytest

from tickets import validation as v


@pytest.mark.parametrize(
    "controle,arguments,attendu",
    [
        pytest.param(v.valider_titre_ticket, ("Erreur API",), True, id="titre-simple"),
        pytest.param(v.valider_titre_ticket, ("   ",), False, id="titre-vide"),
        pytest.param(v.normaliser_reference_ticket, ("42",), "TCK-00042", id="reference-numerique"),
        pytest.param(v.normaliser_reference_ticket, ("ticket_42",), "TCK-00042", id="reference-prefixe"),
        pytest.param(v.normaliser_reference_ticket, ("TCK-0",), None, id="reference-zero"),
        pytest.param(v.normaliser_reference_ticket, (10042,), "TCK-10042", id="reference-entiere"),
        pytest.param(v.valider_tags, (["api", "facturation"],), True, id="tags-distincts"),
        pytest.param(v.valider_tags, (["API", "api"],), False, id="tags-doublons"),
        pytest.param(v.detecter_ticket_doublon, ("Erreur API", ["Erreur API"]), True, id="doublon-identique"),
    ],
)
def test_titres_references_et_tags(controle, arguments, attendu):
    assert controle(*arguments) == attendu


@pytest.mark.parametrize(
    "controle,arguments,attendu",
    [
        pytest.param(v.valider_piece_jointe, ({"nom": "rapport.pdf", "taille_ko": 20},), True, id="piece-pdf"),
        pytest.param(v.valider_piece_jointe, ({"nom": "capture.PNG", "taille_ko": 500},), True, id="piece-image"),
        pytest.param(v.valider_piece_jointe, ({"nom": "archive.pdf.exe", "taille_ko": 20},), False, id="double-extension"),
        pytest.param(v.valider_piece_jointe, ({"nom": "large.csv", "taille_ko": 10241},), False, id="piece-trop-grande"),
        pytest.param(v.normaliser_nom_fichier, (r"C:\temp\rapport.pdf",), "rapport.pdf", id="nom-sans-chemin"),
        pytest.param(v.valider_piece_jointe, ({"nom": "erreur.log", "taille_ko": 3},), True, id="piece-log"),
        pytest.param(v.valider_piece_jointe, ({"nom": "rapport.v2.pdf", "taille_ko": 3},), True, id="piece-nom-versionne"),
        pytest.param(v.valider_piece_jointe, ({"nom": "outil.exe.pdf", "taille_ko": 3},), False, id="executable-cache"),
    ],
)
def test_pieces_jointes(controle, arguments, attendu):
    assert controle(*arguments) == attendu


@pytest.mark.parametrize(
    "controle,arguments,attendu",
    [
        pytest.param(v.valider_filiale, ("fes",), True, id="filiale-casse"),
        pytest.param(v.valider_filiale, ("FES-UNKNOWN",), False, id="filiale-inconnue"),
        pytest.param(v.valider_code_langue, ("darija",), True, id="langue-darija"),
        pytest.param(v.valider_code_langue, ("ES",), False, id="langue-inconnue"),
        pytest.param(v.valider_canal_entree, ("Portail",), True, id="canal-portail"),
        pytest.param(v.valider_liste_filiales, (["FES", "RABAT"],), True, id="liste-filiales"),
        pytest.param(v.valider_priorite, ("p1",), "P1", id="priorite-canonique"),
        pytest.param(v.valider_canal_entree, ("API interne",), True, id="canal-api-interne"),
    ],
)
def test_filiales_langues_et_canaux(controle, arguments, attendu):
    assert controle(*arguments) == attendu


@pytest.mark.parametrize(
    "controle,arguments,attendu",
    [
        pytest.param(v.valider_telephone_maroc, ("+212 600 123 456",), True, id="telephone-international"),
        pytest.param(v.valider_telephone_maroc, ("+33123456789",), False, id="telephone-hors-maroc"),
        pytest.param(v.valider_numero_client, ("CLI-000042",), True, id="client-canonique"),
        pytest.param(v.valider_numero_client, ("client-42",), False, id="client-invalide"),
        pytest.param(v.valider_identifiant_agent, ("AGT-00042",), True, id="agent-canonique"),
        pytest.param(v.valider_liste_destinataires, (["support@demo.ma", "qa@demo.ma"],), True, id="destinataires-uniques"),
        pytest.param(v.valider_code_postal_maroc, ("30000",), True, id="code-postal"),
        pytest.param(v.valider_email_client, ("client@example.test",), True, id="email-canonique"),
    ],
)
def test_coordonnees(controle, arguments, attendu):
    assert controle(*arguments) == attendu


@pytest.mark.parametrize(
    "controle,arguments,attendu",
    [
        pytest.param(v.valider_temps_estime, (60,), True, id="temps-estime"),
        pytest.param(v.valider_montant_positive, (120.50,), True, id="montant-positif"),
        pytest.param(v.valider_montant_positive, (-1,), False, id="montant-negatif-generique"),
        pytest.param(v.valider_reference_facture, ("FAC-2026-000042",), True, id="reference-facture"),
        pytest.param(v.valider_montant_remboursement, (120.0,), True, id="remboursement-sous-plafond"),
        pytest.param(v.valider_plage_dates_ticket, ("2026-01-01", "2026-01-02"), True, id="plage-date-ordonnee"),
    ],
)
def test_montants_et_dates(controle, arguments, attendu):
    assert controle(*arguments) == attendu


@pytest.mark.parametrize(
    "controle,arguments,attendu",
    [
        pytest.param(v.detecter_spam_soumission, ("Le service API est lent.",), False, id="spam-texte-normal"),
        pytest.param(v.detecter_spam_soumission, ("Le service est lent.", ["Le service est lent."]), True, id="spam-repetition"),
        pytest.param(v.extraire_codes_erreur, ("ERR-TCK-004 et err-fac-020",), ["ERR-TCK-004", "ERR-FAC-020"], id="codes-erreur"),
        pytest.param(v.valider_code_resolution, ("res-resolu", {"RES-RESOLU"}), True, id="resolution-canonique"),
        pytest.param(v.valider_motif_transfert, ("Incident transmis à l'équipe API",), True, id="motif-transfert"),
        pytest.param(v.valider_commentaire_interne, ("Diagnostic confirmé.",), True, id="commentaire-interne"),
        pytest.param(v.valider_version_application, ("3.8.0",), True, id="version-semver"),
        pytest.param(v.valider_version_application, ("3.8",), False, id="version-incomplete"),
        pytest.param(v.valider_lien_externe, ("https://docs.example.test/guide",), True, id="lien-https"),
    ],
)
def test_textes(controle, arguments, attendu):
    assert controle(*arguments) == attendu


@pytest.mark.parametrize(
    "controle,arguments,attendu",
    [
        pytest.param(v.valider_champ_texte, ("Résumé de panne", 3, 80), True, id="champ-texte"),
        pytest.param(v.valider_evenement_audit, ({"horodatage": "2026-01-01", "acteur": "agent", "action": "cloture", "reference": "TCK-1", "empreinte": "abc"},), True, id="evenement-audit"),
        pytest.param(v.nettoyer_description_ticket, ("<script>alert(1)</script>",), "&lt;script&gt;alert(1)&lt;/script&gt;", id="description-echappee"),
    ],
)
def test_textes_et_audit(controle, arguments, attendu):
    assert controle(*arguments) == attendu


def test_lot_de_pieces_jointes_valides():
    assert v.valider_piece_jointe_batch([{"nom": "a.pdf", "taille_ko": 1}])["ok"] is True


def test_import_csv_accepte_une_ligne_conforme():
    resultat = v.valider_import_lot_csv(
        "titre,description,priorite,filiale\n"
        "Erreur API,Le service est lent,P2,FES\n"
    )
    assert resultat["ok"] is True
    assert len(resultat["lignes"]) == 1
    assert resultat["erreurs"] == []


def test_import_csv_signale_les_colonnes_manquantes():
    resultat = v.valider_import_lot_csv("titre,description\nPanne,API\n")
    assert resultat["ok"] is False
    assert "colonnes manquantes" in resultat["erreurs"][0]


def test_payload_complet_agrege_les_champs_invalides():
    resultat = v.valider_payload_complet(
        {
            "titre": "",
            "description": "",
            "priorite": "p1",
            "filiale": "FES",
            "langue": "FR",
            "telephone": "0600000000",
            "client": "CLI-000001",
        }
    )
    assert resultat["ok"] is False
    assert set(resultat["erreurs"]) == {"titre", "description"}


def test_nettoyage_description_refuse_un_type_invalide():
    with pytest.raises(TypeError):
        v.nettoyer_description_ticket(None)


@pytest.mark.ticket_ouvert("TCK-1006")
def test_montant_negatif_est_refuse():
    assert v.valider_montant_remboursement(-150.0) is False
    assert v.valider_montant_remboursement(0.0) is False


@pytest.mark.ticket_ouvert("TCK-1007")
def test_priorite_majuscule_est_acceptee():
    assert v.valider_priorite("P1") == "P1"
    assert v.valider_priorite(" p2 ") == "P2"


def test_email_sans_point_domaine_est_refuse():
    assert v.valider_email_client("agent@serveur") is False
    assert v.valider_email_client(" agent@example.test ") is False


def test_doublon_insensible_casse_et_espaces():
    assert v.detecter_ticket_doublon(
        "  Connexion   lente ",
        ["connexion lente"],
    ) is True


def test_plage_dates_inversee_est_refusee():
    assert v.valider_plage_dates_ticket("2026-02-10", "2026-02-09") is False
