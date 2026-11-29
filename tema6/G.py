def dfs(x, prev):
    visit[x] = 1
    for v in a[x]:
        if v == prev:
            continue
        if visit[v] == 1:
            return True
        if visit[v] == 0 and dfs(v, x):
            return True
    visit[x] = 2
    return False

n, m = map(int, input().split())
a = [[] for _ in range(n + 1)]
for _ in range(m):
    u, v = map(int, input().split())
    a[u].append(v)
    a[v].append(u)

visit = [0] * (n + 1)
comp = 0

for i in range(1, n + 1):
    if visit[i] == 0:
        comp += 1
        if dfs(i, -1):
            print('NO')
            break
else:
    if comp == 1:
        print('YES')
    else:
        print('NO')
