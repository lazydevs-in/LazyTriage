import run_dev


def test_windows_port_block_retries_localhost():
    def bind(host, port):
        if host == "127.0.0.1":
            error = OSError("forbidden")
            error.winerror = 10013
            raise error
        assert (host, port) == ("localhost", 8080)

    assert run_dev.choose_host(bind, port=8080, windows=True) == "localhost"