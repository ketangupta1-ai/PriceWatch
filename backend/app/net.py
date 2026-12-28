"""Refuse connections to private networks, so users cannot probe the server's own network."""

import ipaddress

from requests.adapters import HTTPAdapter
from urllib3.connection import HTTPConnection, HTTPSConnection
from urllib3.connectionpool import HTTPConnectionPool, HTTPSConnectionPool


class BlockedAddress(Exception):
    pass


def is_public(address: str) -> bool:
    ip = ipaddress.ip_address(address.split("%")[0])
    ip = getattr(ip, "ipv4_mapped", None) or ip
    return ip.is_global and not ip.is_multicast


def _guard(sock):
    # Checks the address actually connected to, so DNS tricks cannot get around it.
    if not is_public(sock.getpeername()[0]):
        sock.close()
        raise BlockedAddress("this address is on a private network")
    return sock


class _Http(HTTPConnection):
    def _new_conn(self):
        return _guard(super()._new_conn())


class _Https(HTTPSConnection):
    def _new_conn(self):
        return _guard(super()._new_conn())


class _HttpPool(HTTPConnectionPool):
    ConnectionCls = _Http


class _HttpsPool(HTTPSConnectionPool):
    ConnectionCls = _Https


class PublicOnlyAdapter(HTTPAdapter):
    def init_poolmanager(self, *args, **kwargs):
        super().init_poolmanager(*args, **kwargs)
        self.poolmanager.pool_classes_by_scheme = {"http": _HttpPool, "https": _HttpsPool}
