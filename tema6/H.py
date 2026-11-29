from collections import deque

INF = float('inf')

n = int(input())
a = [[int(i) for i in input().split()]for i in range(n)]
s, e = map(int, input().split())
s = s - 1
e = e - 1

dist = [INF] * n
dist[s] = 0
q = deque([s])
parent = [-1] * n

while q:
    node = q.popleft()
    for i in range(n):
        if a[node][i] == 1 and dist[i] == INF:
            dist[i] = dist[node] + 1
            parent[i] = node
            q.append(i)

print(*parent[::-1])
if dist[e] == INF:
    print(-1)
else:
    print(dist[e])
    if dist[e] > 0:
        path = []
        curr = e
        while curr != -1:
            path.append(curr + 1)
            curr = parent[curr]
        print(*path[::-1])
