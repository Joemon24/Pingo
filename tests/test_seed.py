from unittest.mock import MagicMock

import pytest

from scripts import seed_knowledge_base


@pytest.mark.parametrize("overwrite", [False, True])
def test_seed_requires_explicit_overwrite(monkeypatch, overwrite, capsys):
    from app import db

    connect = MagicMock()
    monkeypatch.setattr(db, "connect", connect)
    cursor = connect.return_value.__enter__.return_value.cursor.return_value.__enter__.return_value
    seed_knowledge_base.main(overwrite=overwrite)
    sql, rows = cursor.executemany.call_args.args
    assert len(rows) == 32
    assert ("do update" in sql) is overwrite
    assert ("do nothing" in sql) is not overwrite
    assert ("overwrite enabled" if overwrite else "existing entries preserved") in capsys.readouterr().out
