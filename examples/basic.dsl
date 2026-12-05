# 示例 1：通用粘着语（SOV、后缀、词尾擦化）
# 运行：python3 -m babel --spec examples/basic.dsl --out artifacts/basic
LANGUAGE Proto-Basic {
    PHONOLOGY {
        CONSONANTS: p t k b d g m n s ʃ h l r j w
        VOWELS: a e i o u
        SYLLABLE: (C)V(C)
        STRESS: initial
        TONE: false
    }
    MORPHOLOGY {
        TYPE: AGGLUTINATIVE
        ORDER: SUFFIX
        AFFIX NOUN NUMBER=PLURAL: -na
        AFFIX VERB TENSE=PAST: -ta
    }
    SYNTAX {
        ORDER: SOV
        ADPOSITION: POST
        ADJ_NOUN: ADJ-N
        GEN_NOUN: N-GEN
        QUESTION: PARTICLE
        NEGATION: PRE
    }
    EVOLUTION {
        PHONO_RATE: 1.0
        SOUND_CHANGE { TARGET: p  REPLACEMENT: f  LEFT: ""  RIGHT: #  PROB: 0.3  ACTIVE: 0-5000   PRIORITY: 20 }
        SOUND_CHANGE { TARGET: t  REPLACEMENT: ts LEFT: ""  RIGHT: #  PROB: 0.3  ACTIVE: 800-6000  PRIORITY: 10 }
        SOUND_CHANGE { TARGET: a  REPLACEMENT: ə  LEFT: ""  RIGHT: #  PROB: 0.2  ACTIVE: 0-99999  PRIORITY: 5 }
        SEMANTIC_SHIFT { FROM: stone  TO: tool  TYPE: METAPHOR }
    }
    DIALECT { ENABLED: false GROUPS: 1 SPLIT_THRESHOLD: 5 CONTACT: 0.0 }
    SIMULATION { YEARS: 50000 SEED: 7 }
}
