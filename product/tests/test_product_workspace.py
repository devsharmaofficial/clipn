import json
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from product_workspace import LocalWorkspace, create_router


@pytest.fixture
def library(tmp_path):
    job = tmp_path / "job-1"
    job.mkdir()
    (job / "clip.mp4").write_bytes(b"fixture")
    (job / "edited.mp4").write_bytes(b"fixture")
    (job / "source_metadata.json").write_text("{}")
    def reader(job_id, directory):
        return {"clips": [{"video_url": f"/videos/{job_id}/clip.mp4", "video_title_for_youtube_short": "Title"}]}
    workspace = LocalWorkspace(tmp_path, reader)
    app = FastAPI()
    app.include_router(create_router(workspace))
    return workspace, TestClient(app)


def test_history_survives_new_workspace_and_uses_edited_file(library):
    workspace, client = library
    response = client.put('/api/projects/job-1/state', json={"clips": [{"index": 0, "server_file": "edited.mp4", "active_layers": {"hook": "hello"}}]})
    assert response.status_code == 200
    restarted = LocalWorkspace(workspace.root, workspace.read_result)
    assert restarted.state('job-1')['clips'][0]['active_layers'] == {"hook": "hello"}
    assert restarted.inventory()[1][0]['filename'] == 'edited.mp4'
    assert client.get('/api/projects').json()['projects'][0]['clip_count'] == 1


def test_source_and_draft_survive_reopen(library):
    workspace, client = library
    metadata = workspace.root / 'job-1' / 'source_metadata.json'
    metadata.write_text(json.dumps({'source_video': 'original-video.mp4'}))
    info = client.get('/api/projects/job-1/info').json()
    assert info['source'] == {'kind': 'file', 'label': 'original-video.mp4'}
    assert client.put('/api/projects/job-1/draft').status_code == 200
    restarted = LocalWorkspace(workspace.root, workspace.read_result)
    assert restarted.inventory()[0][0]['draft'] is True
    assert restarted.inventory()[0][0]['source'] == info['source']
    restarted.mark_draft('job-1', False)
    assert client.get('/api/projects/job-1/info').json()['draft'] is False


def test_invalid_update_does_not_replace_saved_state(library):
    workspace, client = library
    payload = {"clips": [{"index": 0, "server_file": "clip.mp4"}]}
    assert client.put('/api/projects/job-1/state', json=payload).status_code == 200
    before = workspace.state('job-1')
    for clip in [{"index": 4}, {"index": 0, "server_file": "../secret"}, {"index": 0, "server_file": "missing.mp4"}]:
        assert client.put('/api/projects/job-1/state', json={"clips": [clip]}).status_code == 422
        assert workspace.state('job-1') == before


def test_symlink_project_excluded_and_missing_video_hidden(library, tmp_path):
    workspace, client = library
    (tmp_path / 'linked').symlink_to(tmp_path / 'job-1', target_is_directory=True)
    assert len(client.get('/api/projects').json()['projects']) == 1
    (tmp_path / 'job-1' / 'clip.mp4').unlink()
    assert client.get('/api/history').json() == {"videos": []}
