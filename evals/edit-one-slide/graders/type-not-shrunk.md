---
type: regex
target: { source: file, path: talk.tex }
pattern: '\\(?:tiny|scriptsize|footnotesize|small|resizebox|scalebox)\b'
match: not_contains
---
