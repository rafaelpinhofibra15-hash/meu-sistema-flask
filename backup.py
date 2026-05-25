import os
import shutil
import zipfile
from datetime import datetime
import time

# Configurações
SOURCE_DIR = r"C:\Users\ICOMON\Documents\LINKS IMPORTANTES"
DEST_DIR = r"G:\Meu Drive\LINKS IMPORTANTES"
BACKUP_NAME_PREFIX = "backup_links_importantes"

def create_backup():
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Iniciando backup...")
    
    # Garantir que a pasta de destino exista
    if not os.path.exists(DEST_DIR):
        try:
            os.makedirs(DEST_DIR)
            print(f"Pasta de destino criada: {DEST_DIR}")
        except Exception as e:
            print(f"Erro ao criar pasta de destino: {e}")
            return

    # Nome do arquivo de backup com data e hora
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    zip_filename = f"{BACKUP_NAME_PREFIX}_{timestamp}.zip"
    zip_filepath = os.path.join(DEST_DIR, zip_filename)

    try:
        print(f"Compactando arquivos em: {zip_filepath}...")
        
        with zipfile.ZipFile(zip_filepath, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for root, dirs, files in os.walk(SOURCE_DIR):
                # Ignorar a pasta do Google Drive se ela estiver dentro da raiz (prevenção de loop)
                if DEST_DIR in root:
                    continue
                    
                for file in files:
                    file_path = os.path.join(root, file)
                    
                    # Ignorar o próprio arquivo zip que está sendo criado se estiver na origem
                    if file == zip_filename:
                        continue
                        
                    # Calcular caminho relativo para o zip
                    rel_path = os.path.relpath(file_path, SOURCE_DIR)
                    
                    # Evitar erro de permissão se o arquivo estiver sendo usado (como o .db)
                    try:
                        zipf.write(file_path, rel_path)
                    except Exception as e:
                        print(f"Aviso: Não foi possível copiar {file}: {e}")

        print(f"✅ Backup concluído com sucesso: {zip_filename}")
        
        # Limpeza: Manter apenas os últimos 7 backups para não encher o Drive
        clean_old_backups()
        
    except Exception as e:
        print(f"❌ Erro crítico durante o backup: {e}")

def clean_old_backups():
    """Remove backups antigos, mantendo apenas os últimos 7."""
    try:
        backups = [f for f in os.listdir(DEST_DIR) if f.startswith(BACKUP_NAME_PREFIX) and f.endswith(".zip")]
        backups.sort() # Ordena por data (pelo timestamp no nome)
        
        if len(backups) > 7:
            for old_backup in backups[:-7]:
                os.remove(os.path.join(DEST_DIR, old_backup))
                print(f"Backup antigo removido: {old_backup}")
    except Exception as e:
        print(f"Aviso ao limpar backups antigos: {e}")

if __name__ == "__main__":
    create_backup()
