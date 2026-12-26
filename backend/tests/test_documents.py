import io, zipfile, pytest
from fastapi.testclient import TestClient
from app.main import create_app


def word():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr(
            "word/document.xml",
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:t>海边</w:t></w:p><w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:t>渡船</w:t></w:p><w:tbl><w:tr><w:tc><w:p><w:t>远方</w:t></w:p></w:tc></w:tr></w:tbl></w:body></w:document>',
        )
    return b.getvalue()


def test_word(tmp_path):
    with TestClient(create_app(tmp_path / "test.db")) as c:
        p = c.post("/api/projects", json={"name": "A"}).json()["id"]
        url = "/api/projects/" + p
        h = {"X-Project-ID": p, "X-File-Name": "book.docx", "X-Title": "Book"}
        raw = word()
        preview = c.post(url + "/documents/preview", headers=h, content=raw).json()
        assert preview["content"] == "海边\n渡船\n远方" and preview["chapters"] == 2
        assert c.get(url + "/novel", headers=h).json() == []
        assert (
            c.post(url + "/documents/confirm", headers=h, content=raw).status_code
            == 409
        )
        h["X-Preview-Token"] = preview["token"]
        assert (
            c.post(url + "/documents/confirm", headers=h, content=raw).json()[
                "source_type"
            ]
            == "docx"
        )
        assert (
            c.post(url + "/documents/preview", headers=h, content=b"bad").status_code
            == 422
        )


def pdf(text="Ferry"):
    from pypdf import PdfWriter
    from pypdf.generic import NameObject, DecodedStreamObject, DictionaryObject

    w = PdfWriter()
    page = w.add_blank_page(300, 300)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
    )
    stream = DecodedStreamObject()
    stream.set_data(f"BT /F1 12 Tf 10 100 Td ({text}) Tj ET".encode())
    page[NameObject("/Contents")] = w._add_object(stream)
    b = io.BytesIO()
    w.write(b)
    return b.getvalue()


def test_pdf(tmp_path):
    with TestClient(create_app(tmp_path / "pdf.db")) as c:
        p = c.post("/api/projects", json={"name": "A"}).json()["id"]
        url = "/api/projects/" + p + "/documents/"
        h = {"X-Project-ID": p, "X-File-Name": "book.pdf", "X-Title": "Book"}
        raw = pdf()
        preview = c.post(url + "preview", headers=h, content=raw).json()
        assert preview["content"].strip() == "Ferry"
        h["X-Preview-Token"] = preview["token"]
        assert (
            c.post(url + "confirm", headers=h, content=raw).json()["source_type"]
            == "pdf"
        )
        for bad in (pdf(""), word(), b"%PDF-"):
            assert c.post(url + "preview", headers=h, content=bad).status_code == 422

def test_isolation(tmp_path):
    with TestClient(create_app(tmp_path/'scope.db')) as c:
        a,b=[c.post('/api/projects',json={'name':name}).json()['id'] for name in 'ab']
        url='/api/projects/'+a+'/documents/'
        h={'X-Project-ID':a,'X-File-Name':'book.docx','X-Title':'Book'}
        raw=word()
        token=c.post(url+'preview',headers=h,content=raw).json()['token']
        assert c.post(url+'confirm',headers={**h,'X-Preview-Token':token,'X-Project-ID':b},content=raw).status_code==404
        assert c.post(url+'confirm',headers={**h,'X-Preview-Token':token},content=raw+b'changed').status_code==409
        assert c.post(url+'preview',headers=h,content=b'x'*4194305).status_code==413
        assert c.get('/api/projects/'+a+'/novel',headers=h).json()==[]
