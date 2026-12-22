import io
import zipfile
import pytest


# --- Health ---

class TestHealth:
    def test_health_returns_200(self, client):
        resp = client.get('/health')
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['status'] == 'healthy'
        assert 'version' in data


# --- Categories ---

class TestCategories:
    def test_get_categories_empty(self, client):
        resp = client.get('/api/categories')
        assert resp.status_code == 200
        assert resp.get_json() == {}

    def test_get_categories_populated(self, populated_client):
        resp = populated_client.get('/api/categories')
        assert resp.status_code == 200
        data = resp.get_json()
        assert 'coding' in data
        assert 'writing' in data


# --- List / Detail ---

class TestPromptsList:
    def test_get_prompts_empty(self, client):
        resp = client.get('/api/prompts')
        assert resp.status_code == 200
        assert resp.get_json() == []

    def test_get_prompts_populated(self, populated_client):
        resp = populated_client.get('/api/prompts')
        assert resp.status_code == 200
        data = resp.get_json()
        assert len(data) == 2

    def test_get_prompt_detail(self, populated_client):
        resp = populated_client.get('/api/prompts/coding/code-review.md')
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['path'] == 'coding/code-review.md'
        assert len(data['sections']) == 2
        assert data['tags'] == ['review', 'quality']
        assert 'raw' in data

    def test_get_prompt_not_found(self, client):
        resp = client.get('/api/prompts/nope/missing.md')
        assert resp.status_code == 404


# --- Create ---

class TestCreatePrompt:
    def test_create_returns_201(self, client):
        resp = client.post('/api/prompts', json={
            'category': 'testing',
            'filename': 'my-prompt',
            'title': 'My Prompt',
            'sections': [{'title': 'Section 1', 'prompt': 'Do something'}],
            'tags': ['test']
        })
        assert resp.status_code == 201
        data = resp.get_json()
        assert data['path'] == 'testing/my-prompt.md'

    def test_create_missing_field(self, client):
        resp = client.post('/api/prompts', json={
            'category': 'testing',
            'title': 'No Sections'
        })
        assert resp.status_code == 400

    def test_create_duplicate(self, client):
        payload = {
            'category': 'coding',
            'filename': 'dupe',
            'title': 'Dupe',
            'sections': [{'title': 'S', 'prompt': 'P'}]
        }
        client.post('/api/prompts', json=payload)
        resp = client.post('/api/prompts', json=payload)
        assert resp.status_code == 409

    def test_create_invalid_filename(self, client):
        resp = client.post('/api/prompts', json={
            'category': 'coding',
            'filename': 'bad.name',
            'title': 'Bad',
            'sections': [{'title': 'S', 'prompt': 'P'}]
        })
        assert resp.status_code == 400

    def test_create_no_json_body(self, client):
        resp = client.post('/api/prompts', content_type='application/json', data='')
        assert resp.status_code == 400


# --- Update ---

class TestUpdatePrompt:
    def test_update_returns_200(self, populated_client):
        resp = populated_client.put('/api/prompts/coding/code-review.md', json={
            'title': 'Updated Title',
            'sections': [{'title': 'New Section', 'prompt': 'New content'}]
        })
        assert resp.status_code == 200

    def test_update_not_found(self, client):
        resp = client.put('/api/prompts/nope/missing.md', json={
            'title': 'Title',
            'sections': [{'title': 'S', 'prompt': 'P'}]
        })
        assert resp.status_code == 404

    def test_update_missing_field(self, populated_client):
        resp = populated_client.put('/api/prompts/coding/code-review.md', json={
            'title': 'Title Only'
        })
        assert resp.status_code == 400


# --- Delete ---

class TestDeletePrompt:
    def test_delete_returns_200(self, populated_client):
        resp = populated_client.delete('/api/prompts/coding/code-review.md')
        assert resp.status_code == 200

    def test_delete_not_found(self, client):
        resp = client.delete('/api/prompts/nope/missing.md')
        assert resp.status_code == 404


# --- Search ---

class TestSearch:
    def test_search_finds_content(self, populated_client):
        resp = populated_client.get('/api/search?q=security')
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['count'] >= 1

    def test_search_no_query(self, client):
        resp = client.get('/api/search')
        assert resp.status_code == 400

    def test_search_empty_query(self, client):
        resp = client.get('/api/search?q=')
        assert resp.status_code == 400

    def test_search_no_results(self, populated_client):
        resp = populated_client.get('/api/search?q=xyznonexistent')
        assert resp.status_code == 200
        assert resp.get_json()['count'] == 0


# --- Tags ---

class TestTags:
    def test_tags_endpoint(self, populated_client):
        resp = populated_client.get('/api/tags')
        assert resp.status_code == 200
        data = resp.get_json()
        # code-review.md has tags: review, quality — returned as {tag: count}
        assert data['review'] == 1
        assert data['quality'] == 1

    def test_tags_empty(self, client):
        resp = client.get('/api/tags')
        assert resp.status_code == 200
        assert resp.get_json() == {}


# --- Download ---

class TestDownload:
    def test_download_returns_file(self, populated_client):
        resp = populated_client.get('/api/prompts/coding/code-review.md/download')
        assert resp.status_code == 200
        assert 'attachment' in resp.headers.get('Content-Disposition', '')
        assert b'Code Review' in resp.data

    def test_download_not_found(self, client):
        resp = client.get('/api/prompts/nope/missing.md/download')
        assert resp.status_code == 404


# --- Import ---

class TestImport:
    def test_import_valid_md(self, client):
        data = {
            'file': (io.BytesIO(b'# Imported Prompt\n\n## Section\n\nContent here\n'), 'test-import.md'),
            'category': 'imported'
        }
        resp = client.post('/api/prompts/import', data=data, content_type='multipart/form-data')
        assert resp.status_code == 201
        assert resp.get_json()['path'] == 'imported/test-import.md'

    def test_import_non_md_rejected(self, client):
        data = {
            'file': (io.BytesIO(b'not markdown'), 'test.txt'),
            'category': 'imported'
        }
        resp = client.post('/api/prompts/import', data=data, content_type='multipart/form-data')
        assert resp.status_code == 400

    def test_import_missing_category(self, client):
        data = {
            'file': (io.BytesIO(b'# Prompt\n'), 'test.md'),
            'category': ''
        }
        resp = client.post('/api/prompts/import', data=data, content_type='multipart/form-data')
        assert resp.status_code == 400

    def test_import_duplicate(self, client):
        data = {
            'file': (io.BytesIO(b'# Prompt\n'), 'dupe.md'),
            'category': 'testing'
        }
        client.post('/api/prompts/import', data=data, content_type='multipart/form-data')
        data['file'] = (io.BytesIO(b'# Prompt\n'), 'dupe.md')
        resp = client.post('/api/prompts/import', data=data, content_type='multipart/form-data')
        assert resp.status_code == 409

    def test_import_no_file(self, client):
        resp = client.post('/api/prompts/import', data={'category': 'test'}, content_type='multipart/form-data')
        assert resp.status_code == 400


# --- Backup ---

def _make_zip(files):
    """Helper: create an in-memory ZIP from a dict of {arcname: content_bytes}"""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as zf:
        for name, content in files.items():
            zf.writestr(name, content)
    buf.seek(0)
    return buf


class TestBackup:
    def test_backup_empty(self, client):
        resp = client.get('/api/backup')
        assert resp.status_code == 200
        assert 'application/zip' in resp.content_type
        with zipfile.ZipFile(io.BytesIO(resp.data)) as zf:
            assert zf.namelist() == []

    def test_backup_populated(self, populated_client):
        resp = populated_client.get('/api/backup')
        assert resp.status_code == 200
        with zipfile.ZipFile(io.BytesIO(resp.data)) as zf:
            names = zf.namelist()
            assert 'coding/code-review.md' in names
            assert 'writing/blog-post.md' in names
            assert b'Code Review' in zf.read('coding/code-review.md')

    def test_backup_preserves_structure(self, populated_client):
        resp = populated_client.get('/api/backup')
        with zipfile.ZipFile(io.BytesIO(resp.data)) as zf:
            for name in zf.namelist():
                parts = name.split('/')
                assert len(parts) == 2, f'Expected category/file.md, got {name}'
                assert parts[1].endswith('.md')


# --- Restore ---

class TestRestore:
    def test_restore_creates_files(self, client):
        zf = _make_zip({
            'coding/my-prompt.md': '# My Prompt\n\n## Section\n\nContent\n',
            'writing/blog.md': '# Blog\n\n## Intro\n\nHello\n'
        })
        resp = client.post('/api/restore', data={
            'file': (zf, 'backup.zip'), 'mode': 'skip'
        }, content_type='multipart/form-data')
        assert resp.status_code == 200
        data = resp.get_json()
        assert len(data['created']) == 2
        assert 'coding/my-prompt.md' in data['created']

    def test_restore_skip_existing(self, populated_client):
        zf = _make_zip({'coding/code-review.md': '# Overwritten\n'})
        resp = populated_client.post('/api/restore', data={
            'file': (zf, 'backup.zip'), 'mode': 'skip'
        }, content_type='multipart/form-data')
        data = resp.get_json()
        assert len(data['skipped']) == 1
        assert len(data['overwritten']) == 0

    def test_restore_overwrite_existing(self, populated_client):
        zf = _make_zip({'coding/code-review.md': '# Replaced Content\n'})
        resp = populated_client.post('/api/restore', data={
            'file': (zf, 'backup.zip'), 'mode': 'overwrite'
        }, content_type='multipart/form-data')
        data = resp.get_json()
        assert len(data['overwritten']) == 1
        # Verify content was actually replaced
        detail = populated_client.get('/api/prompts/coding/code-review.md')
        assert b'Replaced Content' in detail.data

    def test_restore_rejects_non_zip(self, client):
        resp = client.post('/api/restore', data={
            'file': (io.BytesIO(b'not a zip'), 'backup.txt'), 'mode': 'skip'
        }, content_type='multipart/form-data')
        assert resp.status_code == 400

    def test_restore_rejects_traversal(self, client):
        zf = _make_zip({'../../etc/evil.md': 'hacked', '../secret.md': 'stolen'})
        resp = client.post('/api/restore', data={
            'file': (zf, 'backup.zip'), 'mode': 'skip'
        }, content_type='multipart/form-data')
        data = resp.get_json()
        assert len(data['created']) == 0
        assert len(data['errors']) >= 1

    def test_restore_invalid_zip(self, client):
        resp = client.post('/api/restore', data={
            'file': (io.BytesIO(b'garbage data'), 'backup.zip'), 'mode': 'skip'
        }, content_type='multipart/form-data')
        assert resp.status_code == 400

    def test_restore_skips_non_md(self, client):
        zf = _make_zip({
            'coding/prompt.md': '# Valid\n',
            'coding/readme.txt': 'not markdown'
        })
        resp = client.post('/api/restore', data={
            'file': (zf, 'backup.zip'), 'mode': 'skip'
        }, content_type='multipart/form-data')
        data = resp.get_json()
        assert len(data['created']) == 1
        assert 'coding/prompt.md' in data['created']

    def test_restore_no_file(self, client):
        resp = client.post('/api/restore', data={'mode': 'skip'}, content_type='multipart/form-data')
        assert resp.status_code == 400


# --- Permission errors ---

class TestPermissionErrors:
    """Unreadable/unwritable prompts directories should give a clear 403, not a 500."""

    def _deny(self, monkeypatch, client, method):
        def boom(*args, **kwargs):
            raise PermissionError(13, 'Permission denied', '/secret/path')
        monkeypatch.setattr(client.application.prompt_manager, method, boom)

    def test_create_returns_403(self, client, monkeypatch):
        self._deny(monkeypatch, client, 'create_prompt')
        resp = client.post('/api/prompts', json={
            'category': 'coding', 'filename': 'x', 'title': 'X',
            'sections': [{'title': 'S', 'prompt': 'p'}],
        })
        assert resp.status_code == 403
        assert 'Permission denied' in resp.get_json()['error']

    def test_403_does_not_leak_path(self, client, monkeypatch):
        self._deny(monkeypatch, client, 'create_prompt')
        resp = client.post('/api/prompts', json={
            'category': 'coding', 'filename': 'x', 'title': 'X',
            'sections': [{'title': 'S', 'prompt': 'p'}],
        })
        assert '/secret/path' not in resp.get_data(as_text=True)

    def test_delete_returns_403(self, client, monkeypatch):
        self._deny(monkeypatch, client, 'delete_prompt')
        resp = client.delete('/api/prompts/coding/x.md')
        assert resp.status_code == 403

    def test_list_categories_returns_403(self, client, monkeypatch):
        self._deny(monkeypatch, client, 'get_categories')
        resp = client.get('/api/categories')
        assert resp.status_code == 403


class TestReadOnlyFilesystem:
    def test_read_only_filesystem_returns_403(self, client, monkeypatch):
        import errno

        def boom(*args, **kwargs):
            raise OSError(errno.EROFS, 'Read-only file system', '/secret/path')
        monkeypatch.setattr(client.application.prompt_manager, 'create_prompt', boom)
        resp = client.post('/api/prompts', json={
            'category': 'coding', 'filename': 'x', 'title': 'X',
            'sections': [{'title': 'S', 'prompt': 'p'}],
        })
        assert resp.status_code == 403
        assert '/secret/path' not in resp.get_data(as_text=True)

    def test_other_io_errors_remain_server_errors(self, client, monkeypatch):
        import errno

        def boom(*args, **kwargs):
            raise OSError(errno.ENOSPC, 'No space left on device')
        monkeypatch.setattr(client.application.prompt_manager, 'create_prompt', boom)
        client.application.config['PROPAGATE_EXCEPTIONS'] = False
        resp = client.post('/api/prompts', json={
            'category': 'coding', 'filename': 'x', 'title': 'X',
            'sections': [{'title': 'S', 'prompt': 'p'}],
        })
        assert resp.status_code == 500


# --- Secret key ---

class TestSecretKey:
    def test_random_when_unset(self, tmp_path, monkeypatch):
        from siloprompts.web import create_app
        monkeypatch.delenv('SECRET_KEY', raising=False)
        (tmp_path / '.initialized').touch()
        a = create_app(prompts_dir=str(tmp_path))
        b = create_app(prompts_dir=str(tmp_path))
        assert a.config['SECRET_KEY'] != b.config['SECRET_KEY']
        assert a.config['SECRET_KEY'] != 'dev-key-change-in-production'
        assert len(a.config['SECRET_KEY']) >= 32

    def test_env_value_used(self, tmp_path, monkeypatch):
        from siloprompts.web import create_app
        monkeypatch.setenv('SECRET_KEY', 'my-stable-key')
        (tmp_path / '.initialized').touch()
        assert create_app(prompts_dir=str(tmp_path)).config['SECRET_KEY'] == 'my-stable-key'

    def test_empty_env_falls_back_to_random(self, tmp_path, monkeypatch):
        from siloprompts.web import create_app
        monkeypatch.setenv('SECRET_KEY', '')
        (tmp_path / '.initialized').touch()
        assert len(create_app(prompts_dir=str(tmp_path)).config['SECRET_KEY']) >= 32


# --- Hardening: input validation and response headers ---

def _valid(**over):
    body = {'category': 'coding', 'filename': 'x', 'title': 'T',
            'sections': [{'title': 'S', 'prompt': 'p'}]}
    body.update(over)
    return body


class TestOnlyMarkdownAddressable:
    def test_non_md_files_not_readable_writable_or_deletable(self, client):
        app = client.application
        root = app.prompts_dir
        (root / 'notes.txt').write_text('keep')
        (root / '.initialized').write_text('')
        (root / '.git').mkdir()
        (root / '.git' / 'config').write_text('cfg')
        for p in ('notes.txt', '.initialized', '.git/config'):
            assert client.get(f'/api/prompts/{p}').status_code == 404
            assert client.get(f'/api/prompts/{p}/download').status_code in (400, 404)
            put = client.put(f'/api/prompts/{p}', json={'title': 'x', 'sections': [{'title': 'a', 'prompt': 'b'}]})
            assert put.status_code in (400, 404)
            assert client.delete(f'/api/prompts/{p}').status_code in (400, 404)
        assert (root / 'notes.txt').read_text() == 'keep'
        assert (root / '.initialized').exists()
        assert (root / '.git' / 'config').read_text() == 'cfg'


class TestInputValidation:
    @pytest.mark.parametrize('over', [
        {'title': 'a\n## injected'},
        {'sections': [{'title': 'a\n## injected', 'prompt': 'p'}]},
        {'tags': ['ok', 'bad\ntag']},
        {'tags': 'not-a-list'},
        {'sections': 'nope'},
        {'sections': ['nope']},
        {'sections': [{'title': 'a'}]},
        {'sections': [{'title': 5, 'prompt': 'p'}]},
        {'title': 123},
    ])
    def test_create_rejects_bad_data(self, client, over):
        resp = client.post('/api/prompts', json=_valid(**over))
        assert resp.status_code == 400
        assert client.get('/api/prompts').get_json() == []

    def test_non_object_json_body_is_400_not_500(self, client):
        assert client.post('/api/prompts', json=[1, 2]).status_code == 400
        assert client.put('/api/prompts/coding/x.md', json=[1]).status_code == 400

    def test_update_rejects_newline_title(self, client):
        assert client.post('/api/prompts', json=_valid()).status_code == 201
        resp = client.put('/api/prompts/coding/x.md', json={'title': 'a\nb', 'sections': [{'title': 's', 'prompt': 'p'}]})
        assert resp.status_code == 400

    def test_normal_special_characters_still_accepted(self, client):
        body = _valid(title='Say "hi" & <b>x</b>', tags=['c++', 'a b'],
                      sections=[{'title': "It's <fine>", 'prompt': 'multi\nline "prompt"'}])
        assert client.post('/api/prompts', json=body).status_code == 201


class TestNonUtf8:
    def test_detail_returns_422(self, client):
        app = client.application
        (app.prompts_dir / 'coding').mkdir()
        (app.prompts_dir / 'coding' / 'bad.md').write_bytes(b'# T\n\xff\xfe\n')
        resp = client.get('/api/prompts/coding/bad.md')
        assert resp.status_code == 422
        assert 'error' in resp.get_json()
        assert client.get('/api/prompts').status_code == 200

    def test_import_rejects_non_utf8(self, client):
        data = {'category': 'coding', 'file': (io.BytesIO(b'# T\n\xff\xfe'), 'bad.md')}
        resp = client.post('/api/prompts/import', data=data, content_type='multipart/form-data')
        assert resp.status_code == 422

    def test_restore_skips_non_utf8_entries(self, client):
        app = client.application
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as zf:
            zf.writestr('coding/bad.md', b'# T\n\xff\xfe')
            zf.writestr('coding/good.md', '# Good\n\n## S\n\n```\np\n```\n')
        buf.seek(0)
        resp = client.post('/api/restore', data={'file': (buf, 'b.zip'), 'mode': 'skip'}, content_type='multipart/form-data')
        assert resp.status_code == 200
        assert not (app.prompts_dir / 'coding' / 'bad.md').exists()
        assert (app.prompts_dir / 'coding' / 'good.md').exists()


class TestLimitsAndHeaders:
    def test_oversized_body_without_content_length_gets_json_413(self, client):
        app = client.application
        assert app.config['MAX_CONTENT_LENGTH'] == 12 * 1024 * 1024
        big = io.BytesIO(b'x' * (13 * 1024 * 1024))
        resp = client.post('/api/restore', data={'file': (big, 'b.zip')}, content_type='multipart/form-data')
        assert resp.status_code == 413
        assert resp.get_json()['error']

    def test_zip_total_uncompressed_size_capped(self, client):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
            for i in range(120):
                zf.writestr(f'c/f{i}.md', b'a' * 999_000)
        buf.seek(0)
        resp = client.post('/api/restore', data={'file': (buf, 'b.zip')}, content_type='multipart/form-data')
        assert resp.status_code == 400

    def test_security_headers(self, client):
        for url in ('/', '/api/categories', '/health'):
            h = client.get(url).headers
            assert h['X-Content-Type-Options'] == 'nosniff'
            assert h['Referrer-Policy'] == 'same-origin'
