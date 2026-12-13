import heapq

def dijkstra(graph, start):
    n = len(graph)
    dist = [float('inf')] * n
    dist[start] = 0

    pq = [(0, start)]

    while pq:
        cur_time, u = heapq.heappop(pq)

        if cur_time > dist[u]:
            continue

        for v, t_1, t_2 in graph[u]:
            if cur_time <= t_1 and t_2 < dist[v]:
                dist[v] = t_2
                heapq.heappush(pq, (t_2, v))

    return dist


n = int(input())
d, v = map(int, input().split())
r = int(input())

d -= 1
v -= 1

graph = [[] for _ in range(n)]
for _ in range(r):
    a, t_1, b, t_2 = map(int, input().split())
    a -= 1
    b -= 1
    graph[a].append((b, t_1, t_2))

dist = dijkstra(graph, d)

if dist[v] == float('inf'):
    print(-1)
else:
    print(dist[v])
