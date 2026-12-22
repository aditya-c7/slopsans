import { useEffect, useState } from 'react';
import { Extension } from '@tiptap/core';
import { useEditorState } from '@tiptap/react';
import {
  Bold,
  Italic,
  Underline,
  Strikethrough,
  Code,
  Link2,
  List,
  ListOrdered,
  TextQuote,
  Undo2,
  Redo2,
  Search,
  ChevronDown,
  ChevronUp,
  X,
  RemoveFormatting,
} from 'lucide-react';
import {
  search,
  SearchQuery,
  setSearchState,
  findNext,
  findPrev,
  replaceNext,
  replaceAll,
} from 'prosemirror-search';

export const SearchExtension = Extension.create({
  name: 'search',
  addProseMirrorPlugins: () => [search()],
});

function Find({ editor, close }) {
  const [query, setQuery] = useState('');
  const [replacement, setReplacement] = useState('');
  const run = (command) => command(editor.state, editor.view.dispatch);
  useEffect(() => {
    editor.view.dispatch(
      setSearchState(editor.state.tr, new SearchQuery({ search: query, replace: replacement })),
    );
    return () => {
      if (!editor.isDestroyed)
        editor.view.dispatch(setSearchState(editor.state.tr, new SearchQuery({ search: '' })));
    };
  }, [editor, query, replacement]);
  return (
    <div
      className="find"
      onKeyDown={(e) => {
        if (e.key === 'Escape') close();
        if (e.key === 'Enter') {
          e.preventDefault();
          run(e.shiftKey ? findPrev : findNext);
        }
      }}
    >
      <input
        autoFocus
        aria-label="Find"
        placeholder="Find"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
      />
      <button aria-label="Previous match" onClick={() => run(findPrev)}>
        <ChevronUp />
      </button>
      <button aria-label="Next match" onClick={() => run(findNext)}>
        <ChevronDown />
      </button>
      <input
        aria-label="Replace with"
        placeholder="Replace with"
        value={replacement}
        onChange={(e) => setReplacement(e.target.value)}
      />
      <button disabled={!query} onClick={() => run(replaceNext)}>
        Replace
      </button>
      <button disabled={!query} onClick={() => run(replaceAll)}>
        Replace all
      </button>
      <button aria-label="Close search" onClick={close}>
        <X />
      </button>
    </div>
  );
}

const tools = [
  ['Bold', Bold, 'toggleBold', 'bold'],
  ['Italic', Italic, 'toggleItalic', 'italic'],
  ['Underline', Underline, 'toggleUnderline', 'underline'],
  ['Strikethrough', Strikethrough, 'toggleStrike', 'strike'],
  ['Link', Link2, 'link', 'link'],
  ['Bullet list', List, 'toggleBulletList', 'bulletList'],
  ['Numbered list', ListOrdered, 'toggleOrderedList', 'orderedList'],
  ['Quote', TextQuote, 'toggleBlockquote', 'blockquote'],
  ['Code', Code, 'toggleCode', 'code'],
  ['Remove formatting', RemoveFormatting, 'clear'],
];

export default function Toolbar({ editor }) {
  const [finding, setFinding] = useState(false);
  const active = useEditorState({
    editor,
    selector: ({ editor: e }) => ({
      undo: e.can().undo(),
      redo: e.can().redo(),
      level: e.getAttributes('heading').level || 0,
      marks: tools.map(([, , , mark]) => !!mark && e.isActive(mark)),
    }),
  });
  useEffect(() => {
    const key = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'f') {
        e.preventDefault();
        setFinding(true);
        requestAnimationFrame(() => document.querySelector('.find input')?.select());
      }
    };
    window.addEventListener('keydown', key);
    return () => window.removeEventListener('keydown', key);
  }, []);
  function apply(command) {
    const chain = editor.chain().focus();
    if (command === 'link') {
      const value = window.prompt(
        'Link URL (leave blank to remove)',
        editor.getAttributes('link').href || '',
      );
      if (value === null) return;
      const url = value.trim();
      chain.extendMarkRange('link');
      if (!url) return chain.unsetLink().run();
      const href = /^(https?:|mailto:|tel:)/i.test(url) ? url : 'https://' + url;
      if (!URL.canParse(href)) return window.alert('Enter a valid link.');
      if (editor.state.selection.empty && !editor.isActive('link'))
        return chain
          .insertContent({ type: 'text', text: url, marks: [{ type: 'link', attrs: { href } }] })
          .run();
      return chain.setLink({ href }).run();
    }
    if (command === 'clear') return chain.unsetAllMarks().clearNodes().run();
    chain[command]().run();
  }
  return (
    <>
      <div
        role="group"
        aria-label="Formatting"
        className="toolbar"
        onMouseDown={(e) => {
          if (e.target.closest('button')) e.preventDefault();
        }}
      >
        <button
          title="Undo"
          aria-label="Undo"
          disabled={!active.undo}
          onClick={() => apply('undo')}
        >
          <Undo2 />
        </button>
        <button
          title="Redo"
          aria-label="Redo"
          disabled={!active.redo}
          onClick={() => apply('redo')}
        >
          <Redo2 />
        </button>
        <select
          aria-label="Text style"
          value={active.level}
          onChange={(e) => {
            const chain = editor.chain().focus(),
              level = Number(e.target.value);
            if (level) chain.setHeading({ level }).run();
            else chain.setParagraph().run();
          }}
        >
          <option value="0">Paragraph</option>
          {[1, 2, 3].map((n) => (
            <option key={n} value={n}>
              Heading {n}
            </option>
          ))}
        </select>
        {tools.map(([name, Icon, command], i) => (
          <button
            key={name}
            aria-label={name}
            title={name}
            aria-pressed={active.marks[i]}
            onClick={() => apply(command)}
          >
            <Icon />
          </button>
        ))}
        <button
          aria-label="Find and replace"
          title="Find and replace"
          aria-expanded={finding}
          onClick={() => setFinding(!finding)}
        >
          <Search />
        </button>
      </div>
      {finding && (
        <Find
          editor={editor}
          close={() => {
            setFinding(false);
            editor.commands.focus();
          }}
        />
      )}
    </>
  );
}
