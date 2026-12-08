import ssl

import pytest
from httpx import Request, Response, ReadTimeout

from aioxmlrpc.client import Fault, MultiCall, ProtocolError, ServerProxy

RESPONSES = {
    "http://localhost/test_xmlrpc_ok": {
        "status": 200,
        "body": """<?xml version="1.0"?>
<methodResponse>
   <params>
      <param>
         <value><int>1</int></value>
      </param>
   </params>
</methodResponse>""",
    },
    "http://localhost/test_xmlrpc_multi_ok": {
        "status": 200,
        "body": """<?xml version="1.0"?>
<methodResponse>
    <params>
        <param>
            <value>
                <array>
                    <data>
                        <value>
                            <array>
                                <data><value><int>1</int></value></data>
                            </array>
                        </value>
                        <value>
                            <array>
                                <data><value><int>2</int></value></data>
                            </array>
                        </value>
                    </data>
                </array>
            </value>
        </param>
    </params>
</methodResponse>""",
    },
    "http://localhost/test_xmlrpc_fault": {
        "status": 200,
        "body": """<?xml version="1.0"?>
<methodResponse>
  <fault>
    <value>
      <struct>
        <member>
          <name>faultCode</name>
            <value><int>4</int></value>
            </member>
        <member>
           <name>faultString</name>
           <value><string>You are not lucky</string></value>
        </member>
      </struct>
    </value>
  </fault>
</methodResponse>
""",
    },
    "http://localhost/test_http_500": {
        "status": 500,
        "body": """
I am really broken
""",
    },
}


class DummyAsyncClient:
    def __init__(self, exc=None):
        self.exc = exc

    async def post(self, url, *args, **kwargs):
        if self.exc:
            raise self.exc
        response = RESPONSES[url]
        return Response(
            status_code=response["status"],
            headers={},
            text=response["body"],
            request=Request("POST", url),
        )


async def test_xmlrpc_ok():
    client = ServerProxy("http://localhost/test_xmlrpc_ok", session=DummyAsyncClient())
    response = await client.name.space.proxfyiedcall()
    assert response == 1


async def test_xmlrpc_fault():
    client = ServerProxy(
        "http://localhost/test_xmlrpc_fault", session=DummyAsyncClient()
    )

    with pytest.raises(Fault):
        await client.name.space.proxfyiedcall()


async def test_http_500():
    client = ServerProxy("http://localhost/test_http_500", session=DummyAsyncClient())

    with pytest.raises(ProtocolError):
        await client.name.space.proxfyiedcall()


async def test_network_error():
    client = ServerProxy("http://localhost/test_http_timeout", session=DummyAsyncClient(exc=ReadTimeout('timeout')))

    with pytest.raises(ReadTimeout):
        await client.name.space.proxfyiedcall()


async def test_unexpected_error():
    client = ServerProxy("http://nonexistent/nonexistent", session=DummyAsyncClient(exc=OSError()))

    with pytest.raises(ProtocolError):
        await client.name.space.proxfyiedcall()


def test_context_default():
    client = ServerProxy("http://nonexistent/nonexistent")
    ctx = client._session._transport._pool._ssl_context  # type: ignore
    assert ctx.verify_mode is ssl.VerifyMode.CERT_REQUIRED


def test_context_disable():
    client = ServerProxy("http://nonexistent/nonexistent", context=False)
    ctx = client._session._transport._pool._ssl_context  # type: ignore
    assert ctx.verify_mode is ssl.VerifyMode.CERT_NONE


def test_context_custom():
    ctx = ssl.create_default_context()
    client = ServerProxy("http://nonexistent/nonexistent", context=ctx)
    assert client._session._transport._pool._ssl_context is ctx  # type: ignore


async def test_multicall():
    client = ServerProxy(
        "http://localhost/test_xmlrpc_multi_ok", session=DummyAsyncClient()
    )
    mc = MultiCall(client)
    mc.name.space.proxfyiedcall()
    mc.name.space.proxfyiedcall()
    response = await mc()
    assert response[0] == 1
    assert response[1] == 2
