import sys
sys.setrecursionlimit(100000)

def dfs(x, c):
    visit[x] = True
    c.append(x)
    for y in a[x]:
        if not visit[y]:
            dfs(y, c)

n, m = map(int, input().split())
a = [[] for _ in range(n + 1)]
for _ in range(m):
    u, v = map(int, input().split())
    a[u].append(v)
    a[v].append(u)

visit = [False] * (n + 1)
components = []

for start in range(1, n + 1):
    if not visit[start]:
        c = []
        dfs(start, c)
        components.append(c)

print(len(components))
for i in components:
    print(len(i))
    print(*i)
