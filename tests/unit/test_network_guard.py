import socket

import pytest

from anonimizzatore.app import (
    NetworkDisabledError,
    install_network_guard,
    uninstall_network_guard,
)


@pytest.fixture
def guard():
    install_network_guard()
    yield
    uninstall_network_guard()


def test_create_connection_blocked(guard):
    with pytest.raises(NetworkDisabledError):
        socket.create_connection(("example.com", 80))


def test_socket_constructor_blocked(guard):
    with pytest.raises(NetworkDisabledError):
        socket.socket(socket.AF_INET, socket.SOCK_STREAM)


def test_guard_keeps_socket_a_class(guard):
    class Sub(socket.socket):  # i moduli standard (es. ssl) estendono socket.socket
        pass

    assert issubclass(Sub, socket.socket)


def test_uninstall_restores():
    original = socket.socket
    install_network_guard()
    uninstall_network_guard()
    assert socket.socket is original
