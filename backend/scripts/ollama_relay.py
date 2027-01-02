"""Lets containers reach an Ollama that listens only on this computer (see compose.yaml).

Listens on Docker's own address of this computer (host-gateway), not on its network address,
and passes everything on to 127.0.0.1. Every container on this computer can then use Ollama,
without a password. Local development only.
"""

import asyncio
import contextlib
import os
import sys

LISTEN_ON = "host.docker.internal"
TARGET = "127.0.0.1"
PORT = int(os.environ.get("OLLAMA_PORT", "11434"))
CHUNK = 65536


async def _copy(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    with contextlib.suppress(ConnectionError):
        while data := await reader.read(CHUNK):
            writer.write(data)
            await writer.drain()
    writer.close()


async def _relay(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        ollama_reader, ollama_writer = await asyncio.open_connection(TARGET, PORT)
    except OSError:
        writer.close()  # Ollama is not running: the API reports the assistant as unavailable
        return
    await asyncio.gather(_copy(reader, ollama_writer), _copy(ollama_reader, writer))


async def main() -> None:
    try:
        server = await asyncio.start_server(_relay, LISTEN_ON, PORT)
    except OSError as error:
        # Also when Ollama itself already listens on every address, and no relay is needed.
        sys.exit(f"Cannot listen on {LISTEN_ON}:{PORT}: {error}")
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
