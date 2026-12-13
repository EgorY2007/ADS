n, s, f = map(int, input().split())
a = [[int(i) for i in input().split()]for i in range(n)]

s -= 1
f -= 1

visit = [False] * n
dist = [float('inf')] * n
dist[s] = 0

for _ in range(n):
    min_dist = float('inf')
    min_ind = -1
    for i in range(n):
        if not visit[i] and dist[i] < min_dist:
            min_dist = dist[i]
            min_ind = i
            
    if min_ind == -1:
        break

    visit[min_ind] = True
    for i in range(n):
        if a[min_ind][i] >= 0:
            new_dist = dist[min_ind] + a[min_ind][i]
            if new_dist < dist[i]:
                dist[i] = new_dist

if dist[f] != float('inf'):
    print(dist[f])
else:
    print(-1)
