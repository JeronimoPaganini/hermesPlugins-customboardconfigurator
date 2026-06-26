(function() {
  'use strict';
  const {
    React,
    hooks: { useState, useEffect, useCallback },
    fetchJSON,
    components: { Card, CardHeader, CardTitle, CardContent, Button, Input, Label, Separator, Badge },
    utils: { cn },
  } = window.__HERMES_PLUGIN_SDK__ || {};
  if (!React) return;
  const { createElement: h, Fragment } = React;
  function BoardSelector({ boards, selected, onChange }) {
    const [search, setSearch] = useState('');
    const filtered = search ? boards.filter(b =>
      (b.name || '').toLowerCase().includes(search.toLowerCase()) ||
      b.slug.toLowerCase().includes(search.toLowerCase())
    ) : boards;
    return h('div', { className: 'custom-board-configurator-board-list' },
      h('div', { className: 'custom-board-configurator-board-header' },
        h(Label, {}, 'Select Board:'),
        h('input', {
          className: 'custom-board-configurator-board-search',
          type: 'text',
          placeholder: 'Search boards...',
          value: search,
          onChange: e => setSearch(e.target.value),
        })
      ),
      h('div', { className: 'custom-board-configurator-board-cards' },
        filtered.length === 0 && h('span', { className: 'custom-board-configurator-muted' },
          search ? 'No matching boards' : 'No boards found'
        ),
        filtered.map(b => {
          const active = b.slug === selected;
          const accent = b.color || '';
          return h('button', {
            key: b.slug,
            className: 'custom-board-configurator-board-card' + (active ? ' active' : '') + (accent ? ' has-color' : ''),
            onClick: () => onChange(b.slug),
            title: 'Edit board: ' + (b.name || b.slug),
            style: accent ? { borderLeftColor: accent } : undefined,
          },
            b.icon && h('span', { className: 'custom-board-configurator-board-card-icon' }, b.icon),
            h('span', { className: 'custom-board-configurator-board-card-name' }, b.name || b.slug),
            h('span', { className: 'custom-board-configurator-board-card-slug' }, b.slug),
            active && h('span', { className: 'custom-board-configurator-board-card-check' }, '\u2713')
          );
        })
      )
    );
  }
  function Field({ label, value, onChange, placeholder, type, readonly }) {
    const isEmpty = value === null || value === undefined || value === '';
    return h('div', { className: 'custom-board-configurator-field' },
      h(Label, {}, label),
      h(Input, {
        type: type || 'text',
        value: value || '',
        placeholder: isEmpty ? '\u2014 Not set \u2014' : (placeholder || ''),
        onChange: e => onChange(e.target.value),
        readOnly: readonly,
      })
    );
  }
  function EnvVarsEditor({ env, onChange }) {
    const entries = Object.entries(env || {});
    return h('div', { className: 'custom-board-configurator-section-inner' },
      h('h4', {}, 'Environment Variables'),
      entries.map(([k, v], i) =>
        h('div', { key: i, className: 'custom-board-configurator-env-row' },
          h(Input, {
            placeholder: 'Key',
            value: k,
            onChange: e => {
              const next = { ...env };
              delete next[k];
              next[e.target.value] = v;
              onChange(next);
            },
            style: { width: '40%', marginRight: '8px' },
          }),
          h(Input, {
            placeholder: 'Value',
            value: v,
            onChange: e => onChange({ ...env, [k]: e.target.value }),
            style: { width: '40%', marginRight: '8px' },
          }),
          h(Button, {
            variant: 'destructive',
            size: 'sm',
            onClick: () => {
              const next = { ...env };
              delete next[k];
              onChange(next);
            },
          }, '\u2715')
        )
      ),
      h(Button, {
        size: 'sm',
        variant: 'outline',
        onClick: () => onChange({ ...env, '': '' }),
        style: { marginTop: '4px' },
      }, '+ Add Variable')
    );
  }
  function AutomationSettings({ automation, onChange }) {
    const a = automation || {};
    return h('div', { className: 'custom-board-configurator-section-inner' },
      h('h4', {}, 'Automation'),
      h(Field, { label: 'Dispatch Interval (s):', value: a.dispatch_interval_seconds, onChange: v => onChange({ ...a, dispatch_interval_seconds: parseInt(v) || 60 }), type: 'number' }),
      h(Field, { label: 'Failure Limit:', value: a.failure_limit, onChange: v => onChange({ ...a, failure_limit: parseInt(v) || 2 }), type: 'number' }),
      h(Field, { label: 'Max Spawn:', value: a.max_spawn, onChange: v => onChange({ ...a, max_spawn: parseInt(v) || 2 }), type: 'number' }),
      h(Field, { label: 'Stale Timeout (s):', value: a.dispatch_stale_timeout_seconds, onChange: v => onChange({ ...a, dispatch_stale_timeout_seconds: parseInt(v) || 14400 }), type: 'number' }),
      h('div', { className: 'custom-board-configurator-field' },
        h(Label, {}, 'Auto-decompose:'),
        h('input', {
          type: 'checkbox',
          checked: a.auto_decompose !== false,
          onChange: e => onChange({ ...a, auto_decompose: e.target.checked }),
        })
      ),
      h(Field, { label: 'Decompose per tick:', value: a.auto_decompose_per_tick, onChange: v => onChange({ ...a, auto_decompose_per_tick: parseInt(v) || 3 }), type: 'number' }),
    );
  }
  function NewBoardForm({ onCreated }) {
    const [slug, setSlug] = useState('');
    const [name, setName] = useState('');
    const [workdir, setWorkdir] = useState('');
    const [gitRemote, setGitRemote] = useState('');
    const [defaultBranch, setDefaultBranch] = useState('main');
    const [creating, setCreating] = useState(false);
    const [error, setError] = useState('');
    const handleCreate = useCallback(async () => {
      if (!slug.trim()) { setError('Slug is required'); return; }
      setCreating(true);
      setError('');
      try {
        await fetchJSON('/api/plugins/custom-board-configurator/boards', {
          method: 'POST',
          body: JSON.stringify({
            slug: slug.trim(),
            name: name.trim(),
            working_directory: workdir.trim(),
            git_remote: gitRemote.trim(),
            git_default_branch: defaultBranch || 'main',
          }),
          headers: { 'Content-Type': 'application/json' },
        });
        setSlug(''); setName(''); setWorkdir(''); setGitRemote(''); setDefaultBranch('main');
        if (onCreated) onCreated();
      } catch (e) {
        setError(e.message || 'Failed to create board');
      } finally {
        setCreating(false);
      }
    }, [slug, name, workdir, gitRemote, defaultBranch, onCreated]);
    return h('div', { className: 'custom-board-configurator-new-board' },
      h('h3', {}, 'Create New Board'),
      h(Field, { label: 'Slug:', value: slug, onChange: setSlug, placeholder: 'my-project' }),
      h(Field, { label: 'Name:', value: name, onChange: setName, placeholder: 'My Project' }),
      h(Field, { label: 'Working Directory:', value: workdir, onChange: setWorkdir, placeholder: '/home/user/project' }),
      h(Field, { label: 'Git Remote:', value: gitRemote, onChange: setGitRemote, placeholder: 'ssh://git@host/repo.git' }),
      h(Field, { label: 'Default Branch:', value: defaultBranch, onChange: setDefaultBranch, placeholder: 'main' }),
      error && h('p', { className: 'custom-board-configurator-error' }, error),
      h(Button, { onClick: handleCreate, disabled: creating }, creating ? 'Creating...' : '+ Create Board')
    );
  }
  function CustomBoardConfiguratorPage() {
    const [boards, setBoards] = useState([]);
    const [selectedSlug, setSelectedSlug] = useState(null);
    const [config, setConfig] = useState(null);
    const [saving, setSaving] = useState(false);
    const [saveMsg, setSaveMsg] = useState('');
    const [refreshKey, setRefreshKey] = useState(0);
    const refresh = useCallback(() => setRefreshKey(k => k + 1), []);
    useEffect(() => {
      fetchJSON('/api/plugins/custom-board-configurator/boards')
        .then(data => {
          if (Array.isArray(data)) setBoards(data);
        })
        .catch(() => {});
    }, [refreshKey]);
    useEffect(() => {
      if (!selectedSlug) { setConfig(null); return; }
      fetchJSON('/api/plugins/custom-board-configurator/boards/' + encodeURIComponent(selectedSlug))
        .then(data => setConfig(data))
        .catch(() => setConfig(null));
    }, [selectedSlug, refreshKey]);
    const handleSave = useCallback(async () => {
      if (!selectedSlug || !config) return;
      setSaving(true);
      setSaveMsg('');
      try {
        await fetchJSON('/api/plugins/custom-board-configurator/boards/' + encodeURIComponent(selectedSlug), {
          method: 'PUT',
          body: JSON.stringify(config),
          headers: { 'Content-Type': 'application/json' },
        });
        setSaveMsg('Saved successfully');
        setTimeout(() => setSaveMsg(''), 3000);
      } catch (e) {
        setSaveMsg('Save failed: ' + (e.message || 'unknown error'));
      } finally {
        setSaving(false);
      }
    }, [selectedSlug, config]);
    const handleDelete = useCallback(async () => {
      if (!selectedSlug || !confirm('Delete board ' + selectedSlug + '?')) return;
      try {
        await fetchJSON('/api/plugins/custom-board-configurator/boards/' + encodeURIComponent(selectedSlug), {
          method: 'DELETE',
          body: JSON.stringify({ archive: true }),
          headers: { 'Content-Type': 'application/json' },
        });
        setSelectedSlug(null);
        setConfig(null);
        refresh();
      } catch (e) {
        alert('Delete failed: ' + e.message);
      }
    }, [selectedSlug, refresh]);
    const setField = useCallback((key, value) => {
      setConfig(c => c ? { ...c, [key]: value } : c);
    }, []);
    const setEnv = useCallback((env) => setField('env', env), [setField]);
    const setAutomation = useCallback((a) => setField('automation', a), [setField]);
    const selectedBoard = boards.find(b => b.slug === selectedSlug);
    return h('div', { className: 'custom-board-configurator-page' },
      h('h2', {}, 'Custom Board Configuration'),
      h(BoardSelector, {
        boards: boards,
        selected: selectedSlug,
        onChange: setSelectedSlug,
      }),
      selectedBoard && h('h3', { className: 'custom-board-configurator-board-title' },
        'Board: ', selectedBoard.name || selectedBoard.slug
      ),
      config && h(Fragment, {},
        h(Card, { className: 'custom-board-configurator-section' },
          h(CardHeader, {}, h(CardTitle, {}, 'General Settings')),
          h(CardContent, {},
            h(Field, { label: 'Display Name:', value: config.name, onChange: v => setField('name', v) }),
            h(Field, { label: 'Board Slug:', value: config.slug, readonly: true }),
            h(Field, { label: 'Working Directory:', value: config.working_directory || config.default_workdir, onChange: v => setField('working_directory', v), placeholder: '/home/user/project' }),
            h(Field, { label: 'Git Remote:', value: config.git_remote, onChange: v => setField('git_remote', v), placeholder: 'ssh://git@host:port/user/repo.git' }),
            h(Field, { label: 'Default Branch:', value: config.git_default_branch || 'main', onChange: v => setField('git_default_branch', v) }),
            h(Field, { label: 'Icon:', value: config.icon, onChange: v => setField('icon', v) }),
            h(Field, { label: 'Color:', value: config.color, onChange: v => setField('color', v), type: 'color' }),
          ),
        ),
        h(Card, { className: 'custom-board-configurator-section' },
          h(CardHeader, {}, h(CardTitle, {}, 'Environment Variables')),
          h(CardContent, {},
            h(EnvVarsEditor, { env: config.env || {}, onChange: setEnv }),
          ),
        ),
        h(Card, { className: 'custom-board-configurator-section' },
          h(CardHeader, {}, h(CardTitle, {}, 'Automation')),
          h(CardContent, {},
            h(AutomationSettings, { automation: config.automation || {}, onChange: setAutomation }),
          ),
        ),
        h('div', { className: 'custom-board-configurator-actions' },
          h('div', { className: 'custom-board-configurator-actions-buttons' },
            h(Button, { onClick: handleSave, disabled: saving, className: 'custom-board-configurator-btn-save' }, saving ? 'Saving...' : 'Save Configuration'),
            h(Button, { onClick: handleDelete, variant: 'destructive' }, 'Delete Board'),
          ),
          saveMsg && h(Badge, { variant: saveMsg.includes('fail') ? 'destructive' : 'default' }, saveMsg),
        ),
      ),
      h(Separator, { style: { margin: '24px 0' } }),
      h(NewBoardForm, { onCreated: () => { setSelectedSlug(null); refresh(); } }),
    );
  }
  window.__HERMES_PLUGINS__.register("custom-board-configurator", CustomBoardConfiguratorPage);
})();
