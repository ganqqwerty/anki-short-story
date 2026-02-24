"""Tests for prompt.py — Jinja2 template rendering.

What these protect against:
  - Regressions in template rendering logic
  - Crashes on invalid templates
  - Missing access to card fields (word, definition, sentence, again_count)

What they DON'T protect against:
  - Changes to Jinja2 library itself
  - OpenAI API changes (tested separately in test_llm.py if implemented)
"""

from anki_short_story.prompt import render_prompt


class TestRenderPrompt:
    def test_simple_template(self):
        cards = [{"word": "Frau", "definition": "woman", "sentence": "Diese Frau ist schön", "again_count": "3"}]
        template = "Word: {{ cards[0].word }}"
        assert render_prompt(cards, template) == "Word: Frau"

    def test_loop(self):
        cards = [
            {"word": "Frau", "definition": "woman", "sentence": "Die Frau", "again_count": "1"},
            {"word": "klein", "definition": "small", "sentence": "klein Haus", "again_count": "2"},
        ]
        template = "{% for c in cards %}{{ c.word }}{% if not loop.last %}, {% endif %}{% endfor %}"
        assert render_prompt(cards, template) == "Frau, klein"

    def test_loop_last(self):
        cards = [{"word": "a", "definition": "", "sentence": "", "again_count": "1"}]
        template = "{% for c in cards %}{{ c.word }}{% if not loop.last %} ||| {% endif %}{% endfor %}"
        assert render_prompt(cards, template) == "a"

    def test_conditional(self):
        cards = [{"word": "test", "definition": "", "sentence": "context", "again_count": "1"}]
        template = "{% if cards[0].definition %}Has def{% else %}No def{% endif %}"
        assert render_prompt(cards, template) == "No def"

    def test_invalid_syntax(self):
        cards = []
        template = "{% for c in cards %}"  # missing endfor
        assert render_prompt(cards, template) is None

    def test_empty_cards(self):
        template = "Start{% for c in cards %}X{% endfor %}End"
        assert render_prompt([], template) == "StartEnd"

    def test_all_fields_accessible(self):
        cards = [{"word": "W", "definition": "D", "sentence": "S", "again_count": "5"}]
        template = "{{ cards[0].word }}-{{ cards[0].definition }}-{{ cards[0].sentence }}-{{ cards[0].again_count }}"
        assert render_prompt(cards, template) == "W-D-S-5"

    def test_loop_index(self):
        cards = [
            {"word": "a", "definition": "", "sentence": "", "again_count": "1"},
            {"word": "b", "definition": "", "sentence": "", "again_count": "2"},
        ]
        template = "{% for c in cards %}{{ loop.index }}:{{ c.word }}{% if not loop.last %} {% endif %}{% endfor %}"
        assert render_prompt(cards, template) == "1:a 2:b"

    def test_real_world_template(self):
        """Test with a template close to the default config."""
        cards = [
            {"word": "Frau", "definition": "woman", "sentence": "Die Frau ist schön", "again_count": "2"},
            {"word": "klein", "definition": "small", "sentence": "Das Haus ist klein", "again_count": "1"},
        ]
        template = "Words: {% for card in cards %}{{ card.word }} ({{ card.sentence }}){% if not loop.last %} ||| {% endif %}{% endfor %}"
        result = render_prompt(cards, template)
        assert result == "Words: Frau (Die Frau ist schön) ||| klein (Das Haus ist klein)"


class TestRenderPromptExtraContext:
    """Tests for the extra_context parameter."""

    def test_extra_context_none_behaves_like_old_signature(self):
        cards = [{"word": "Katze", "definition": "cat", "sentence": "Die Katze", "again_count": "1"}]
        template = "{{ cards[0].word }}"
        assert render_prompt(cards, template, extra_context=None) == "Katze"

    def test_extra_context_injects_variable(self):
        cards = [{"word": "Hund", "definition": "dog", "sentence": "Der Hund", "again_count": "2"}]
        template = "Genre: {{ Genre }}. Word: {{ cards[0].word }}"
        result = render_prompt(cards, template, extra_context={"Genre": "comedy"})
        assert result == "Genre: comedy. Word: Hund"

    def test_extra_context_multiple_variables(self):
        cards = []
        template = "{{ Mood }} {{ Setting }}"
        result = render_prompt(cards, template, extra_context={"Mood": "tense", "Setting": "forest"})
        assert result == "tense forest"

    def test_extra_context_accessible_alongside_cards(self):
        cards = [{"word": "Baum", "definition": "tree", "sentence": "Der Baum", "again_count": "0"}]
        template = "{{ Protagonist }} sees {{ cards[0].word }}"
        result = render_prompt(cards, template, extra_context={"Protagonist": "Anna"})
        assert result == "Anna sees Baum"

    def test_extra_context_empty_dict_works(self):
        cards = [{"word": "Haus", "definition": "house", "sentence": "Das Haus", "again_count": "1"}]
        template = "{{ cards[0].word }}"
        result = render_prompt(cards, template, extra_context={})
        assert result == "Haus"
