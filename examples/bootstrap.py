from babel import SoundChange, apply_sound_change, generate_language

state = generate_language(42)
print(f"{state.name}: {len(state.phonemes)} phonemes, {len(state.lexicon)} lexemes")
print("snapshot:", state.state_id)

symbols = {phoneme.symbol for phoneme in state.phonemes}
if "a" in symbols and "e" in symbols:
    evolved = apply_sound_change(
        state,
        SoundChange(rule_id="a-to-e-v1", target="a", replacement="e"),
        logical_time=1_000,
    )
    print("evolved snapshot:", evolved.state_id)
    print("recorded changes:", len(evolved.history[-1].changes))
else:
    print("example sound change skipped: seed 42 did not select both a and e")
