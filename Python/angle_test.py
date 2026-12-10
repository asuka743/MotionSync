import numpy as np

points = np.array([
    [0, 0, 0],
    [0, 1, 0],
    [1, 1, 0],
    [1, 1, 0],
    [2, 2, 0]
])

joints = [
    (0, 1, 2),
    (1, 2, 3),
    (2, 3, 4)
]

def calculate_angle(a, b, c):
    u = a - b
    v = c - b

    if np.linalg.norm(u) * np.linalg.norm(v) < 1e-8:
        return None
    
    cosine_angle = np.dot(u, v) / (np.linalg.norm(u) * np.linalg.norm(v))
    result = np.arccos(np.clip(cosine_angle, -1.0, 1.0))

    return np.degrees(result)

raw_bends = []

for a,b,c in joints:
    angle = calculate_angle(points[a], points[b], points[c])
    if angle is None:
        break

    raw_bends.append(180 - angle)

print(raw_bends)
print("Number of joints:", len(raw_bends))

