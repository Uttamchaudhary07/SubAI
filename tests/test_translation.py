from subtitle_ai.translation.providers import make_provider

def test_identity(): assert make_provider("identity").translate("hello","en","hi")=="hello"
