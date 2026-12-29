import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import yaml
import tasks

from pins import CONFIGS, pin_images


ROOT = Path(__file__).resolve().parents[1]
ONSITE = Path("servers/ergebnisse.fritz.box/turniere/config.env")
STACKS = {"beta": "turniere-beta", "production": "turniere"}


class PinTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        for config in (*CONFIGS.values(), ONSITE):
            target = self.root / config
            target.parent.mkdir(parents=True)
            target.write_bytes((ROOT / config).read_bytes())

    def test_only_selected_stack_changes_and_reapplying_does_not_write(self):
        for name, stack in STACKS.items():
            selected = Path("servers/host001.turnie.re") / stack / "config.env"
            self.assertEqual(CONFIGS[name], selected)
            untouched = {p: (self.root / p).read_bytes()
                         for p in (*CONFIGS.values(), ONSITE) if p != selected}
            path = self.root / selected
            before = path.read_text().splitlines()
            pin_images(name, "a" * 40, "b" * 40, root=self.root)
            lines = path.read_text().splitlines()
            for component, sha in (("backend", "a" * 40), ("frontend", "b" * 40)):
                self.assertIn(f"TURNIERE_{component.upper()}_IMAGE="
                              f"ghcr.io/malaber/turniere-{component}:sha-{sha}", lines)
            self.assertEqual([x for x in lines if "_IMAGE=" not in x],
                             [x for x in before if "_IMAGE=" not in x])
            with patch.object(Path, "write_text") as write:
                pin_images(name, "a" * 40, "b" * 40, root=self.root)
                write.assert_not_called()
            pin_images(name, "c" * 40, "d" * 40, "gitlab", self.root)
            self.assertIn("turniere-backend/production/commits:" + "c" * 40, path.read_text())
            self.assertIn("turniere-frontend/production/commits:" + "d" * 40, path.read_text())
            for p, original in untouched.items():
                self.assertEqual((self.root / p).read_bytes(), original)

    def test_validation_precedes_writes(self):
        path = self.root / CONFIGS["beta"]
        original = path.read_bytes()
        for args in (("both", "a" * 40, "b" * 40), ("beta", "latest", "b" * 40),
                     ("beta", "a" * 40, "main"), ("beta", "a" * 40, "b" * 40, "other")):
            with self.assertRaises(ValueError):
                pin_images(*args, root=self.root)
            self.assertEqual(path.read_bytes(), original)
        for broken in (original + b"\nTURNIERE_FRONTEND_IMAGE=duplicate\n",
                       original.replace(b"TURNIERE_FRONTEND_IMAGE=", b"OTHER=")):
            path.write_bytes(broken)
            with self.assertRaises(ValueError):
                pin_images("beta", "a" * 40, "b" * 40, root=self.root)
            self.assertEqual(path.read_bytes(), broken)


class DeploymentTests(unittest.TestCase):
    def test_player_details_are_data_sent_only_to_beta(self):
        with patch("subprocess.run") as run:
            tasks.beta_add_player.body(None, "12", "8", "Player@example.test")
            command, = run.call_args.args
            self.assertIn("docker exec -i turniere-beta-backend", command[-1])
            self.assertNotIn("example.test", command[-1])
            self.assertEqual(json.loads(run.call_args.kwargs["input"]), {
                "tournament_id": 12, "team_id": 8, "email": "player@example.test"
            })

    def test_playbooks_and_compose_are_isolated(self):
        ports = set()
        for name, stack in STACKS.items():
            play, = yaml.safe_load((ROOT / f"ansible/deploy_{name}.yml").read_text())
            self.assertEqual(play["hosts"], "host001.turnie.re:&hetzner")
            self.assertEqual(play["vars"]["environment_name"], stack)
            self.assertEqual(play["tasks"], [
                {"ansible.builtin.import_tasks": "tasks/deploy_turniere_parametrized.yml"}
            ])
            prefix = "beta." if name == "beta" else ""
            api = f"https://{prefix}api.turnie.re"
            web = f"https://{prefix}turnie.re"
            self.assertEqual(play["post_tasks"][0]["loop"], [api + "/healthz", web])
            config = dict(line.split("=", 1) for line in (ROOT / CONFIGS[name]).read_text().splitlines()
                          if line and not line.startswith("#"))
            self.assertEqual(config["TURNIERE_API_URL"], api)
            compose = yaml.safe_load((ROOT / "services/docker" / stack / "docker-compose.yml").read_text())
            for service, options in compose["services"].items():
                self.assertEqual(options["container_name"], f"{stack}-{service}")
                if service == "database":
                    self.assertEqual(options["volumes"], ["./local/database:/var/lib/postgresql/data"])
                else:
                    key = f"TURNIERE_{service.upper()}_IMAGE"
                    self.assertIn(key, options["image"])
                    self.assertRegex(config[key], rf"^(ghcr\.io/malaber/turniere-{service}:sha-|"
                                                  rf"registry\.gitlab\.com/turniere/turniere-{service}/"
                                                  r"production/commits:)[a-f0-9]{40}$")
                    host = (api if service == "backend" else web).removeprefix("https://")
                    self.assertTrue(any(f"Host(`{host}`)" in label
                                        for label in options["labels"]))
                port = options["ports"][0].rsplit(":", 1)[0]
                if port.startswith("$"):
                    port = config[port[2:-1]]
                self.assertNotIn(port, ports)
                ports.add(port)

    def test_compose_reconciles_missing_and_changed_services(self):
        tasks = yaml.safe_load((ROOT / "ansible/tasks/deploy_turniere_parametrized.yml").read_text())
        module = tasks[-1]["community.docker.docker_compose_v2"]
        self.assertEqual(module["state"], "present")
        self.assertEqual(module["project_name"], "{{ environment_name }}")
        self.assertEqual(module["pull"], "missing")
        self.assertEqual(module["recreate"], "auto")
        self.assertNotIn("remove_volumes", module)

    def test_deploy_jobs_are_manual_and_independently_serialized(self):
        pipeline = yaml.safe_load((ROOT / ".gitlab-ci.yml").read_text())
        rule, = pipeline[".deploy"]["rules"]
        self.assertEqual(rule["when"], "manual")
        self.assertIn("$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH", rule["if"])
        self.assertNotIn("deploy", pipeline)
        self.assertNotIn("update_image_version", pipeline)
        for name in STACKS:
            job = pipeline[f"deploy_{name}"]
            self.assertEqual(job["extends"], ".deploy")
            self.assertEqual(job["environment"]["name"], name)
            self.assertEqual(job["resource_group"], f"deploy-{name}")
            self.assertEqual(job["script"], [f"inv deploy-{name}"])
