# Two illegal Zeus Strikers teams

Each example changes one selection decision in the legal Zeus Strikers XI. Paste one complete object into **POST /teams** in the interactive docs. The replies below were captured from the running API.

## Zeus Double Duty

Keep the same 99.0-credit XI and give Shadab Khan both leadership roles.

**Request body**

```json
{
  "captain": "P029",
  "owner": "Zeeshan Arshad",
  "player_ids": ["P122", "P089", "P056", "P075", "P076", "P029", "P065", "P068", "P066", "P114", "P140"],
  "team_name": "Zeus Double Duty",
  "vice_captain": "P029"
}
```

**HTTP 400 · response body**

```json
{"detail": {"message": "Invalid fantasy team", "problems": ["Captain and vice-captain cannot be the same player"]}}
```

## Zeus One Transfer

Replace Shan Masood (P076, 6.0 credits) with Hammad Azam (P003, 7.5). The role count stays the same and the squad now costs 100.5 credits.

**Request body**

```json
{
  "captain": "P029",
  "owner": "Zeeshan Arshad",
  "player_ids": ["P122", "P089", "P056", "P075", "P003", "P029", "P065", "P068", "P066", "P114", "P140"],
  "team_name": "Zeus One Transfer",
  "vice_captain": "P065"
}
```

**HTTP 400 · response body**

```json
{"detail": {"message": "Invalid fantasy team", "problems": ["Team has 100.5 credits, but maximum is 100"]}}
```
