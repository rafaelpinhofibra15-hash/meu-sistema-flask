import database

perfis = database.get_all_profiles()
for p in perfis:
    if 'ISA' in p['nome']:
        print(f'Nome: {p["nome"]} -> Slug: {p["slug"]}')
