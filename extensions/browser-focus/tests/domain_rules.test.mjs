import assert from 'node:assert/strict';
import test from 'node:test';

import { classifyDomain, extractSafeDomain } from '../domain_rules.mjs';

test('extractSafeDomain strips paths, queries, ports, and www while rejecting internal hosts', () => {
  assert.equal(
    extractSafeDomain('https://www.Moodle.Bogazici.Edu.Tr/course/view.php?id=42#week-3'),
    'moodle.bogazici.edu.tr',
  );
  assert.equal(extractSafeDomain('http://localhost:3000/d/abc'), null);
  assert.equal(extractSafeDomain('http://127.0.0.1:8092/health'), null);
  assert.equal(extractSafeDomain('chrome://extensions'), null);
  assert.equal(extractSafeDomain('file:///Users/example/notes.pdf'), null);
});

test('classifyDomain enforces allow-list mode by default and matches subdomains', () => {
  assert.deepEqual(classifyDomain('moodle.bogazici.edu.tr'), {
    domain: 'moodle.bogazici.edu.tr',
    category: 'education',
  });
  assert.deepEqual(classifyDomain('gist.github.com'), {
    domain: 'gist.github.com',
    category: 'development',
  });
  assert.equal(classifyDomain('random-private-forum.example.org', { allowListOnly: true }), null);
  assert.deepEqual(
    classifyDomain('leetcode.com', { allowListOnly: true, customAllowList: ['leetcode.com'] }),
    { domain: 'leetcode.com', category: 'uncategorized' },
  );
  assert.deepEqual(
    classifyDomain('random-blog.example.org', { allowListOnly: false }),
    { domain: 'random-blog.example.org', category: 'uncategorized' },
  );
});
