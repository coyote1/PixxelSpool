"""Signed in at the https address, then opened at the http address of the same name: the browser does not let http replace
or see the cookie of https. The sign-in there has its own cookie, or the right password led back to the sign-in for ever."""
from helper import Client, begin, done, ok
from filament_tool import auth
from filament_tool.main import app

begin()
auth.set_password("secret1")


class Browser(Client):
    """Keeps cookies as browsers do: by name for the whole host, a secure one is neither sent nor replaced over http."""
    jar: dict = {}

    def request(self, method, path, json=None, headers=None, data=b""):
        https = (headers or {}).get("x-forwarded-proto") == "https"
        self.cookies = {k: v for k, (v, secure) in self.jar.items() if https or not secure}
        a = super().request(method, path, json, headers, data)
        for line in a.set_cookies:
            name, _, rest = line.partition("=")
            if not https and self.jar.get(name, ("", False))[1]:
                continue
            value = rest.split(";")[0].strip('"')
            self.jar.pop(name, None)
            if value:
                self.jar[name] = (value, "secure" in rest.lower())
        return a


b, tls = Browser(app), {"x-forwarded-proto": "https"}
inside = lambda h=None: b.get("/api/overview", headers=h).status_code
login = lambda h=None: b.post("/api/auth/login", json={"password": "secret1"}, headers=h).status_code
ok("https: signed in", login(tls) == 200 and inside(tls) == 200)
ok("the cookie of https is secure", [v[1] for v in b.jar.values()] == [True], b.jar)
ok("http: signed out", inside() == 401)
ok("http: signed in with the password", login() == 200 and inside() == 200, b.jar)
ok("https still signed in", inside(tls) == 200)
ok("http: signed out again", b.post("/api/auth/logout", json={}).status_code == 200 and inside() == 401)
b.jar.clear()
b.jar[auth.COOKIE] = (auth.token(), False)      # signed in over http before the update
ok("an old cookie goes on", inside() == 200)
ok("and can be signed out", b.post("/api/auth/logout", json={}).status_code == 200 and inside() == 401, b.jar)
done()
