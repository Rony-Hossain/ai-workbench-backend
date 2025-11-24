from workbench.backend.src.core.tools import write_file, run_shell


def test_write_and_run(tmp_path):
    f = tmp_path / "hello.txt"
    write_file(str(f), "hello")
    assert f.exists()
    r = run_shell('echo hi')
    assert 'hi' in r['stdout']
