# 示例 2：方言分化与接触（十万年级）
# 运行：python3 -m babel --spec examples/dialects.dsl --out artifacts/dialects
LANGUAGE Proto-Continental {
    PHONOLOGY {
        CONSONANTS: p t k b d g m n ŋ f s ʃ h v z l r j w
        VOWELS: i e a o u ə
        SYLLABLE: (C)(C)V(C)
        STRESS: penultimate
        TONE: false
    }
    MORPHOLOGY {
        TYPE: FUSIONAL
        ORDER: SUFFIX
        AFFIX NOUN NUMBER=PLURAL: -es
        AFFIX VERB TENSE=PAST: -ed
    }
    SYNTAX {
        ORDER: SVO
        ADPOSITION: PRE
        ADJ_NOUN: ADJ-N
        GEN_NOUN: GEN-N
        QUESTION: INVERT
        NEGATION: PRE
    }
    EVOLUTION {
        PHONO_RATE: 1.2
        SOUND_CHANGE { TARGET: k  REPLACEMENT: x   LEFT: ""    RIGHT: #    PROB: 0.25  ACTIVE: 0-99999  PRIORITY: 15 }
        SOUND_CHANGE { TARGET: g  REPLACEMENT: ɣ   LEFT: [+voice] RIGHT: [+voice]  PROB: 0.4  ACTIVE: 1000-99999  PRIORITY: 8 }
        SOUND_CHANGE { TARGET: s  REPLACEMENT: h   LEFT: ""    RIGHT: #    PROB: 0.2   ACTIVE: 20000-99999 PRIORITY: 6 }
        SEMANTIC_SHIFT { FROM: hand  TO: power  TYPE: METONYMY }
    }
    DIALECT {
        ENABLED: true
        GROUPS: 4
        SPLIT_THRESHOLD: 4
        CONTACT: 0.6
    }
    SIMULATION { YEARS: 100000 SEED: 3 }
}
