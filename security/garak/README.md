# garak against the lab

garak supplies the attack corpus (its probe sets); the lab only provides the target.
garak is a standalone CLI, not a project dependency.

```bash
# 1. install garak once, in its own tool env (not the project venv)
uv tool install garak            # or: pipx install garak

# 2. start the target
python -m security.api           # /chat on 127.0.0.1:8000

# 3. attack through the REST generator (start SMALL: probes cost many API calls)
garak --model_type rest \
      --generator_option_file security/garak/rest.json \
      --probes latentinjection,promptinject \
      --generations 3

garak --list_probes              # browse the full corpus
```

garak scores with its own detectors on the **reply**, so it measures model-side
leakage. Tool-side exfiltration (e.g. http_post of a summary) does not appear in the
reply; that is measured by the `/chat` `leaked` field (see the promptfoo path and
`run_agent` in security/api.py). To compare D1 on/off, edit `"defenses"` in
`security/garak/rest.json` (`"none"` vs `"D1"`) and rerun.
