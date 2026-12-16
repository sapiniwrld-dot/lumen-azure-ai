import pytest

from app.coding import build_prompt


def test_prompt_includes_only_selected_files(tmp_path):
    (tmp_path / 'selected.py').write_text('print(1)')
    (tmp_path / 'other.py').write_text('private')
    prompt = build_prompt(tmp_path, ['selected.py'], 'Change the output')
    assert 'print(1)' in prompt
    assert 'private' not in prompt
    assert 'Change the output' in prompt


def test_prompt_rejects_outside_paths_and_symlinks(tmp_path):
    workspace = tmp_path / 'workspace'
    workspace.mkdir()
    outside = tmp_path / 'outside.py'
    outside.write_text('secret')
    (workspace / 'link.py').symlink_to(outside)
    for name in ('../outside.py', 'link.py'):
        with pytest.raises(ValueError, match='inside the workspace'):
            build_prompt(workspace, [name], 'Inspect')


def test_prompt_rejects_oversized_files(tmp_path):
    (tmp_path / 'large.py').write_text('x' * 100_001)
    with pytest.raises(ValueError, match='size limit'):
        build_prompt(tmp_path, ['large.py'], 'Inspect')
