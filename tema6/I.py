from collections import deque

n = int(input())
x1, y1 = map(int, input().split())
x2, y2 = map(int, input().split())

move = [(2, 1), (2, -1), (-2, 1), (-2, -1), (1, 2), (1, -2), (-1, 2), (-1, -2)]

q = deque([[(x1, y1)]])

visit = [[False] * (n + 1) for _ in range(n + 1)]
visit[x1][y1] = True

while q:
    path = q.popleft()
    x, y = path[-1]
    
    if x == x2 and y == y2:
        print(len(path) - 1)
        for px, py in path:
            print(px, py)
        break
        
    for dx, dy in move:
        nx, ny = x + dx, y + dy
        
        if 1 <= nx <= n and 1 <= ny <= n and not visit[nx][ny]:
            visit[nx][ny] = True
            q.append(path + [(nx, ny)])
