# 示例 3：孤立语（SVO、前置词、单音节为主）
# 运行：python3 -m babel --spec examples/isolating.dsl --out artifacts/isolating
LANGUAGE Proto-Isolating {
    PHONOLOGY {
        CONSONANTS: p t k m n ŋ s h l j
        VOWELS: i a u ɔ ɛ
        SYLLABLE: CV
        STRESS: initial
        TONE: true
    }
    MORPHOLOGY {
        TYPE: ISOLATING
        ORDER: SUFFIX
    }
    SYNTAX {
        ORDER: SVO
        ADPOSITION: PRE
        ADJ_NOUN: N-ADJ
        GEN_NOUN: N-GEN
        QUESTION: PARTICLE
        NEGATION: PRE
    }
    EVOLUTION {
        PHONO_RATE: 0.8
        SOUND_CHANGE { TARGET: p  REPLACEMENT: f  LEFT: #  RIGHT: ""  PROB: 0.2  ACTIVE: 0-8000  PRIORITY: 10 }
        SOUND_CHANGE { TARGET: ɔ  REPLACEMENT: o  LEFT: "" RIGHT: ""  PROB: 0.5  ACTIVE: 0-8000  PRIORITY: 5 }
    }
    DIALECT { ENABLED: true GROUPS: 2 SPLIT_THRESHOLD: 6 CONTACT: 0.3 }
    SIMULATION { YEARS: 8000 SEED: 11 }
}
