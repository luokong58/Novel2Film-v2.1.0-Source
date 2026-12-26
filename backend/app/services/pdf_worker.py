"""Isolate parsing from the API process. Never open links or attachments."""

import io, sys
from pypdf import PdfReader


def extract(data):
    if not data.startswith(b"%PDF-"):
        raise ValueError
    doc = PdfReader(io.BytesIO(data))
    if doc.is_encrypted or len(doc.pages) > 300:
        raise ValueError
    parts = []
    length = 0
    for page in doc.pages:
        text = page.extract_text()
        length += len(text)
        if length > 4194304:
            raise ValueError
        parts.append(text)
    return "\n\n".join(parts)


def _worker(data, output):
    with output:
        try:
            result = extract(data)
        except Exception:
            return
        output.send_bytes(result.encode("utf-8"))


def extract_isolated(data):
    # The windowed executable has no stdin/stdout. Use a private pipe instead.
    import multiprocessing

    context = multiprocessing.get_context("spawn")
    reader, writer = context.Pipe(duplex=False)
    process = context.Process(target=_worker, args=(data, writer), daemon=True)
    with reader, writer:
        process.start()
        writer.close()
        try:
            if not reader.poll(6):
                raise TimeoutError
            return reader.recv_bytes(4 * 4194304).decode("utf-8")
        finally:
            process.join(0.2)
            if process.is_alive():
                process.terminate()
                process.join()
            process.close()


if __name__ == "__main__":
    if sys.platform.startswith("linux"):
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    sys.stdout.buffer.write(extract(sys.stdin.buffer.read()).encode())
