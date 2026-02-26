# Anki API Cookbook

Practical patterns extracted from [FooSoft/anki-connect](https://github.com/FooSoft/anki-connect) —
the most comprehensive production-quality collection of Anki API usage in any add-on.
AnkiConnect's own HTTP/CORS/timer scaffolding is stripped; what remains is the Anki API.

---

## A. Prerequisites: Safe Collection Access

Never access `mw.col` or its sub-objects directly in business logic. Wrap each in a
dedicated getter that raises a descriptive exception if the object is unavailable:

```python
def collection(self):
    col = mw.col
    if col is None:
        raise Exception('collection is not available')
    return col

def decks(self):
    d = self.collection().decks
    if d is None:
        raise Exception('decks are not available')
    return d

def scheduler(self):
    s = self.collection().sched
    if s is None:
        raise Exception('scheduler is not available')
    return s

def database(self):
    db = self.collection().db
    if db is None:
        raise Exception('database is not available')
    return db

def media(self):
    m = self.collection().media
    if m is None:
        raise Exception('media is not available')
    return m
```

This turns `AttributeError: 'NoneType'` deep in a stack trace into a clear error message.

### Bracketing Every Write

Any modification to the collection must be bracketed with `requireReset()` / `maybeReset()`.
These tell Anki's main window that UI state may be stale and needs refreshing:

```python
def startEditing(self):
    mw.requireReset()

def stopEditing(self):
    if mw.col is not None:
        mw.maybeReset()
```

Always use `try/finally` so `stopEditing` runs even on exception. Call `autosave()` inside the bracket after each write:

```python
self.startEditing()
try:
    # ... modify notes, cards, decks ...
    self.collection().autosave()
finally:
    self.stopEditing()
```

Skipping this causes the reviewer and deck browser to show stale state after a write.

---

## B. Creating Notes

```python
import anki.notes

def create_note(collection, model_name: str, deck_name: str,
                fields: dict[str, str], tags: list[str]) -> anki.notes.Note:
    model = collection.models.byName(model_name)
    if model is None:
        raise Exception('model was not found: {}'.format(model_name))

    deck = collection.decks.byName(deck_name)
    if deck is None:
        raise Exception('deck was not found: {}'.format(deck_name))

    note = anki.notes.Note(collection, model)
    note.model()['did'] = deck['id']   # set target deck
    note.tags = tags

    for name, value in fields.items():
        for key in note.keys():
            if name.lower() == key.lower():
                note[key] = value
                break

    return note
```

Add the note to the collection and verify it produced cards:

```python
self.startEditing()
n_cards = collection.addNote(note)
if n_cards < 1:
    raise Exception('all cards would be empty — note was not added')
collection.autosave()
self.stopEditing()

return note.id
```

### Duplicate Detection

Check the first field's checksum against existing notes before calling `addNote`:

```python
import anki.utils

first_field_value = note.fields[0].strip()
if not first_field_value:
    return 'empty'

csum = anki.utils.fieldChecksum(first_field_value)
existing_ids = collection.db.list(
    'select id from notes where csum=?', csum
)
if existing_ids:
    return 'duplicate'
```

To restrict the duplicate check to a single deck and its children:

```python
deck_id = collection.decks.byName(deck_name)['id']
child_ids = {deck_id} | {v for _, v in collection.decks.children(deck_id)}

for note_id in existing_ids:
    card_deck_ids = collection.db.list(
        'select did from cards where nid=?', note_id
    )
    if any(did in child_ids for did in card_deck_ids):
        return 'duplicate_in_deck'
```

---

## C. Reading Notes and Cards

### Fetch by ID

```python
from anki.errors import NotFoundError

try:
    note = collection.get_note(note_id)   # raises NotFoundError if missing
except NotFoundError:
    raise Exception('note not found: {}'.format(note_id))

try:
    card = collection.get_card(card_id)
except NotFoundError:
    raise Exception('card not found: {}'.format(card_id))
```

### Search

```python
# Returns list[int] of note IDs matching Anki search syntax:
note_ids = list(map(int, collection.findNotes('deck:MyDeck tag:review')))

# Returns list[int] of card IDs:
card_ids = list(map(int, collection.findCards('is:due')))
```

### Read Fields

```python
model = card.model()
note  = card.note()

# Build field-name → ordinal map:
field_map = {fld['name']: fld['ord'] for fld in model['flds']}

# Read by name:
value = note.fields[field_map['Front']]

# Build full field dict:
fields = {
    fld['name']: {'value': note.fields[fld['ord']], 'order': fld['ord']}
    for fld in model['flds']
}
```

### Navigate Between Note and Cards

```python
note  = card.note()        # Note from Card
model = card.model()       # model dict from Card

# All card IDs for a note:
card_ids = collection.db.list(
    'select id from cards where nid=? order by ord', note.id
)
```

---

## D. Updating Notes and Cards

### Update Fields

```python
self.startEditing()
for name, value in new_fields.items():
    if name in note:
        note[name] = value
note.flush()
collection.autosave()
self.stopEditing()
```

### Update Tags

```python
# Add or remove tags on a specific note:
note.addTag('my-tag')
note.delTag('old-tag')
note.flush()

# Bulk tag update across many notes at once:
self.startEditing()
collection.tags.bulkAdd(note_ids, 'tag1 tag2', add=True)   # add=False to remove
self.stopEditing()

# Replace one tag with another across a set of notes:
for nid in note_ids:
    note = collection.get_note(nid)
    if note.hasTag(old_tag):
        note.delTag(old_tag)
        note.addTag(new_tag)
        note.flush()
mw.requireReset()
```

### Update Card Properties

```python
card.factor = 2500          # ease factor (250 = 25%)
card.ivl    = 14            # interval in days
card.due    = 7             # due position or day offset
card.queue  = 0             # queue type (0=new, 1=learning, 2=review, -1=suspended)
card.flush()
```

### Reset Cards

```python
import anki.utils

scids = anki.utils.ids2str(card_ids)

# Reset to new:
self.startEditing()
collection.db.execute(
    'update cards set type=0,queue=0,left=0,ivl=0,due=0,odue=0,factor=0 where id in ' + scids
)
self.stopEditing()

# Reset to relearning:
self.startEditing()
collection.db.execute('update cards set type=3,queue=1 where id in ' + scids)
self.stopEditing()
```

### Delete Notes

```python
self.startEditing()
collection.remNotes(note_ids)   # also removes all cards for those notes
collection.autosave()
self.stopEditing()
```

---

## E. Deck Management

### Create or Get Deck

```python
# Creates deck if it does not exist; returns int deck ID:
did = collection.decks.id(deck_name)
```

### Look Up / List Decks

```python
deck = collection.decks.byName(deck_name)   # dict or None
if deck is None:
    raise Exception('deck not found: {}'.format(deck_name))

all_names = collection.decks.allNames()     # list[str]
```

### Move Cards Between Decks

```python
import anki.utils

self.startEditing()
did  = collection.decks.id(target_deck_name)
mod  = anki.utils.intTime()
usn  = collection.usn()
scids = anki.utils.ids2str(card_ids)

# Remove from any filtered (dynamic) deck first:
collection.sched.remFromDyn(card_ids)

# Then move into target deck:
collection.db.execute(
    'update cards set usn=?, mod=?, did=? where id in ' + scids, usn, mod, did
)
self.stopEditing()
```

### Deck Config

```python
config = collection.decks.confForDid(did)   # returns config dict
```

### Delete Deck

Since Anki 2.1.28, deleting a deck also deletes its cards (there is no other option):

```python
try:
    self.startEditing()
    did = collection.decks.id(deck_name)
    collection.decks.rem(did, cardsToo=True)
finally:
    self.stopEditing()
```

---

## F. Note-Type (Model) Management

### Look Up Models

```python
model     = collection.models.byName(model_name)   # dict or None
all_names = collection.models.allNames()            # list[str]
```

### Create a Model

```python
mm = collection.models

m = mm.new(model_name)
# For a cloze note type:
# from anki.consts import MODEL_CLOZE
# m['type'] = MODEL_CLOZE

# Add fields (in order):
for field_name in ['Front', 'Back', 'Extra']:
    fm = mm.newField(field_name)
    mm.addField(m, fm)

# Add card templates:
t = mm.newTemplate('Card 1')
t['qfmt'] = '{{Front}}'
t['afmt'] = '{{FrontSide}}<hr id=answer>{{Back}}'
mm.addTemplate(m, t)

# Optional: custom CSS:
m['css'] = '.card { font-size: 20px; }'

mm.add(m)
```

### Update a Model

```python
# Modify fields or templates in the model dict, then save:
mm.update_dict(model)   # NOT mm.save(model)
```

### Add a Field to an Existing Model

```python
mm = collection.models
model = mm.byName(model_name)
if model is None:
    raise Exception('model not found: {}'.format(model_name))

if field_name not in mm.fieldMap(model):
    field = mm.newField(field_name)
    mm.addField(model, field)

mm.update_dict(model)
```

### Inspect Fields and Templates

```python
# Fields:
for fld in model['flds']:
    print(fld['name'], fld['ord'], fld['font'])

# Templates:
for tmpl in model['tmpls']:
    print(tmpl['name'], tmpl['qfmt'], tmpl['afmt'])
```

---

## G. Media

### Store a File

```python
# From bytes (e.g. base64-decoded data URI):
stored_name = collection.media.writeData(filename, media_bytes)

# From local path:
with open(local_path, 'rb') as f:
    stored_name = collection.media.writeData(filename, f.read())

# From URL:
import urllib.request
with urllib.request.urlopen(url) as resp:
    stored_name = collection.media.writeData(filename, resp.read())
```

`writeData` returns the actual stored filename (which may differ from `filename` if a
collision occurred). Always use the returned name when embedding.

### Skip Unchanged Files

```python
import hashlib

data = open(path, 'rb').read()
md5 = hashlib.md5(data).hexdigest()
if md5 != known_hash:
    collection.media.writeData(filename, data)
```

### Embed in a Field

```python
# Image:
note['Front'] += '<img src="{}">'.format(stored_name)

# Audio or video:
note['Front'] += '[sound:{}]'.format(stored_name)
```

---

## H. Tags (Collection-Level)

```python
# All tags in the collection:
all_tags = collection.tags.all()

# Clean up orphaned tags (tags on deleted notes):
collection.tags.registerNotes()
```

---

## I. Review / Scheduler

### Answer a Card

```python
card.start_timer()                        # must call before answering
collection.sched.answerCard(card, ease)   # ease: 1=Again, 2=Hard, 3=Good, 4=Easy
```

### Suspend / Unsuspend

```python
collection.sched.suspendCards(card_ids)     # suspend
collection.sched.unsuspendCards(card_ids)   # unsuspend

# Check if suspended:
is_suspended = (card.queue == -1)
```

### Check if Due

```python
is_due = bool(collection.findCards('cid:{} is:due'.format(card_id)))
```

### Review History

```python
COLUMNS = ['id', 'cid', 'ease', 'ivl', 'lastIvl', 'factor', 'time', 'type']
rows = collection.db.all(
    'select {} from revlog where cid=?'.format(', '.join(COLUMNS)),
    card_id
)
reviews = [dict(zip(COLUMNS, row)) for row in rows]

# Intervals only:
intervals = collection.db.list('select ivl from revlog where cid=?', card_id)
```

---

## J. Raw Database Access

Use the high-level API whenever possible. Drop to raw SQL only when no higher-level
method exists.

```python
# Single scalar value:
count = col.db.scalar('select count() from revlog where id > ?', cutoff)

# List of values from first column:
note_ids = col.db.list('select id from notes where csum=?', csum)

# All rows as list of tuples:
rows = col.db.all('select id, ivl from revlog where cid=?', card_id)

# Named columns (zip pattern):
COLUMNS = ['id', 'cid', 'ease', 'ivl', 'lastIvl', 'factor', 'time', 'type']
rows = col.db.all(
    'select {} from revlog where cid=?'.format(', '.join(COLUMNS)),
    card_id
)
result = [dict(zip(COLUMNS, row)) for row in rows]

# Write (only when no higher-level API exists):
col.db.execute('update cards set did=? where id in ' + scids, new_deck_id)
```

### ID List Utility

Always use `anki.utils.ids2str` for `IN (...)` clauses — never format IDs into SQL strings:

```python
import anki.utils

scids = anki.utils.ids2str(card_ids)   # → "(1234,5678,9012)"
col.db.execute('update cards set did=? where id in ' + scids, new_did)

# Filter a list of IDs to those that actually exist:
valid_ids = col.db.list(
    'select id from notes where id in ' + anki.utils.ids2str(candidate_ids)
)
```

### Timestamp and Checksum Utilities

```python
import anki.utils

mod = anki.utils.intTime()                   # current epoch seconds (int)
csum = anki.utils.fieldChecksum(field_val)   # used in duplicate detection
```

---

## K. Bulk Operations Pattern

When operating on a list of IDs, return `None` (or `{}`) per item that fails rather
than aborting the whole batch:

```python
def get_ease_factors(card_ids: list[int]) -> list[int | None]:
    result = []
    for cid in card_ids:
        try:
            card = collection.get_card(cid)
            result.append(card.factor)
        except NotFoundError:
            result.append(None)
    return result
```

Richer variant returning a dict per card:

```python
def cards_info(card_ids: list[int]) -> list[dict]:
    result = []
    for cid in card_ids:
        try:
            card  = collection.get_card(cid)
            note  = card.note()
            model = card.model()
            fields = {
                fld['name']: {'value': note.fields[fld['ord']], 'order': fld['ord']}
                for fld in model['flds']
            }
            result.append({
                'cardId':    card.id,
                'fields':    fields,
                'modelName': model['name'],
                'factor':    card.factor,
                'interval':  card.ivl,
                'lapses':    card.lapses,
            })
        except NotFoundError:
            result.append({})
    return result
```

The caller receives a list of the same length as the input, with `None` or `{}` for
missing items.

---

## Appendix: Version Compatibility

Anki's API changes between versions. Always read the installed source rather than
relying on memory or training data:

```
ANKI_SRC=~/Library/Application Support/AnkiProgramFiles/.venv/lib/python3.13/site-packages
```

When a feature is version-gated, use a tuple comparison:

```python
import aqt

anki_version = tuple(int(x) for x in aqt.appVersion.split('.'))

if anki_version < (2, 1, 45):
    raise Exception('Minimum supported Anki version: 2.1.45')

if anki_version >= (2, 1, 55):
    raise NotFoundError(msg, None, None, None)   # new signature
else:
    raise NotFoundError(msg)                      # old signature
```

Notable API changes:
- **2.1.28**: `decks.rem()` always requires `cardsToo=True`; decks without cards cannot be deleted
- **2.1.45**: `collection.get_note()` / `collection.get_card()` replace older `getNote()` / `getCard()`
- **2.1.52**: `aqt.import_export.importing.import_file` added
- **2.1.55**: `NotFoundError` constructor signature changed (added 3 extra args)
