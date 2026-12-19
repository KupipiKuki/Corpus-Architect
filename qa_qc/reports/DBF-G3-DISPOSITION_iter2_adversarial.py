import hashlib, json, sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
sys.path.insert(0, str(Path.cwd() / 'tests'))
import pytest
import test_disposition as td
from corpus_architect.errors import DispositionError

@pytest.mark.parametrize('case', ['tamper-correlation', 'missing-manifest'])
def test_adversarial(tmp_path, monkeypatch, case):
    _h, result = td._sealed(tmp_path, monkeypatch)
    if case == 'tamper-correlation':
        td._decide(result)
        side = result.attempt_dir / 'architect_decision.json'
        doc = json.loads(side.read_text(encoding='utf-8'))
        doc['record_sha256'] = '0' * 64
        side.write_text(json.dumps(doc, indent=2) + '\n', encoding='utf-8')
        before = side.read_bytes()
        with pytest.raises(DispositionError) as exc:
            td._decide(result)
        assert side.read_bytes() == before
        print(f"TAMPERED CORRELATION: bounded_refusal={str(exc.value)[:180]!r}; unchanged=True")
    else:
        record = json.loads((result.attempt_dir/'attempt_record.json').read_text(encoding='utf-8'))
        raw = Path(record['package']['manifest'])
        manifest = next(p for p in (raw, result.attempt_dir/raw) if p.is_file())
        saved = manifest.read_bytes()
        manifest.unlink()
        try:
            with pytest.raises(DispositionError) as exc:
                td._decide(result)
            assert not (result.attempt_dir/'architect_decision.json').exists()
            print(f"MISSING REQUIRED MANIFEST: bounded_refusal={str(exc.value)[:180]!r}; sidecar_absent=True")
        finally:
            manifest.write_bytes(saved)

if __name__ == '__main__':
    raise SystemExit(pytest.main([__file__, '-q', '-s']))
