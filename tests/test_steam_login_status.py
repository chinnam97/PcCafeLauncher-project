from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import main


def steam_user(
    *,
    most_recent: str = "0",
    allow_auto_login: str = "0",
    remember_password: str = "0",
) -> dict[str, str]:
    return {
        "steam_id": "123",
        "account": "test-account",
        "persona": "Test User",
        "most_recent": most_recent,
        "allow_auto_login": allow_auto_login,
        "remember_password": remember_password,
    }


class SteamLoginStatusTests(unittest.TestCase):
    def status_for(self, users: list[dict[str, str]], *, running: bool) -> dict:
        with (
            patch.object(main, "candidate_steam_roots", return_value=[Path("C:/Steam")]),
            patch.object(main, "steam_login_users", return_value=users),
            patch.object(main, "steam_process_running", return_value=running),
        ):
            return main.steam_login_status()

    def test_running_steam_does_not_require_login_guidance_without_most_recent(self) -> None:
        status = self.status_for([steam_user(allow_auto_login="1")], running=True)

        self.assertTrue(status["likely_login_available"])
        self.assertFalse(main.steam_login_needs_attention(status))

    def test_remembered_user_does_not_require_guidance_when_steam_is_stopped(self) -> None:
        status = self.status_for([steam_user(remember_password="1")], running=False)

        self.assertTrue(status["likely_login_available"])
        self.assertFalse(main.steam_login_needs_attention(status))

    def test_remember_password_is_independent_from_disabled_auto_login(self) -> None:
        status = self.status_for(
            [steam_user(allow_auto_login="0", remember_password="1")],
            running=False,
        )

        self.assertTrue(status["likely_login_available"])
        self.assertFalse(main.steam_login_needs_attention(status))

    def test_single_user_is_displayed_when_most_recent_field_is_missing(self) -> None:
        user = steam_user(remember_password="1")

        status = self.status_for([user], running=False)

        self.assertEqual(status["recent_user"], user)

    def test_stopped_steam_without_remembered_user_still_requires_guidance(self) -> None:
        status = self.status_for([steam_user()], running=False)

        self.assertFalse(status["likely_login_available"])
        self.assertTrue(main.steam_login_needs_attention(status))

    def test_running_steam_makes_guidance_redundant_without_users(self) -> None:
        status = self.status_for([], running=True)

        self.assertTrue(status["likely_login_available"])
        self.assertFalse(main.steam_login_needs_attention(status))

    def test_loginusers_vdf_with_only_remember_password_is_parsed(self) -> None:
        vdf = '''
"users"
{
    "123"
    {
        "AccountName"       "test-account"
        "PersonaName"       "Test User"
        "RememberPassword"  "1"
    }
}
'''
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            config_dir = root / "config"
            config_dir.mkdir()
            (config_dir / "loginusers.vdf").write_text(vdf, encoding="utf-8")

            users = main.steam_login_users([root])

        self.assertEqual(len(users), 1)
        self.assertEqual(users[0]["most_recent"], "0")
        self.assertEqual(users[0]["allow_auto_login"], "0")
        self.assertEqual(users[0]["remember_password"], "1")

    def test_attention_fast_path_skips_process_query_for_remembered_user(self) -> None:
        with (
            patch.object(main, "candidate_steam_roots", return_value=[Path("C:/Steam")]),
            patch.object(
                main,
                "steam_login_users",
                return_value=[steam_user(remember_password="1")],
            ),
            patch.object(main, "steam_process_running") as process_query,
        ):
            needs_attention = main.steam_login_needs_attention()

        self.assertFalse(needs_attention)
        process_query.assert_not_called()

    def test_cancelled_library_scan_returns_without_enumerating_manifests(self) -> None:
        with patch.object(main, "candidate_steam_roots", return_value=[Path("C:/Steam")]):
            games = main.installed_steam_games(lambda: True)

        self.assertEqual(games, [])


if __name__ == "__main__":
    unittest.main()
