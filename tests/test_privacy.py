"""RNF-0003 - los numeros de WhatsApp nunca se guardan en claro."""

from app.privacy import hash_wa_number


def test_el_mismo_numero_produce_siempre_el_mismo_hash():
    assert hash_wa_number("51987654321", salt="sal") == hash_wa_number("51987654321", salt="sal")


def test_numeros_distintos_producen_hashes_distintos():
    assert hash_wa_number("51987654321", salt="sal") != hash_wa_number("51987654322", salt="sal")


def test_el_salt_cambia_el_resultado():
    assert hash_wa_number("51987654321", salt="sal-a") != hash_wa_number(
        "51987654321", salt="sal-b"
    )


def test_el_hash_no_contiene_el_numero_original():
    h = hash_wa_number("51987654321", salt="sal")
    assert "51987654321" not in h
    assert len(h) == 64
