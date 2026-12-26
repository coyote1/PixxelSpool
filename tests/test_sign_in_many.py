"""Many browsers are signed in: a new sign-in without "Stay signed in" counts, although its session is the shortest."""
from helper import begin, done, ok
from filament_tool import auth

begin()
auth.set_password("secret1")
old = [auth.token() for _ in range(auth.MAX_SESSIONS)]
short = auth.token(1)
ok("the new one is signed in", auth.valid(short))
ok("the oldest had to go", not auth.valid(old[0]) and auth.valid(old[-1]))
ok("no more than allowed", sum(auth.valid(t) for t in old + [short]) == auth.MAX_SESSIONS)
long = auth.token()
ok("the next one, too", auth.valid(long))
done()
