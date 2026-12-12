import os

# Tests never call the Anthropic API; vision has its own test with a fake client.
os.environ["CROWDCUT_VISION"] = "off"
