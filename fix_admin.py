import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import sys
import os

def get_db_credentials():
    """Получает доступы к БД из переменных окружения или использует дефолтные"""
    db_url = os.environ.get('DATABASE_URL')
    
    if db_url and db_url.startswith('postgresql://'):
        try:
            # Парсим строку вида postgresql://user:password@host:port/dbname
            parts = db_url.split('://')[1].split('@')
            user_pass = parts[0].split(':')
            host_db = parts[1].split('/')
            
            return {
                "user": user_pass[0],
                "password": user_pass[1] if len(user_pass) > 1 else "",
                "host": host_db[0].split(':')[0],
                "database": host_db[1]
            }
        except Exception:
            pass
            
    # Дефолтные значения для локальной разработки (БЕЗ боевых паролей)
    return {
        "host": "localhost",
        "database": "avzap",
        "user": "postgres",
        "password": "postgres" # Введите свой локальный пароль здесь, если он отличается
    }

def emergency_fix():
    """Экстренное восстановление базы данных"""
    print("🚨 ЗАПУСК ЭКСТРЕННОГО ВОССТАНОВЛЕНИЯ БАЗЫ ДАННЫХ")
    print("=" * 60)
    
    creds = get_db_credentials()
    
    try:
        # Подключаемся к PostgreSQL без транзакций
        conn = psycopg2.connect(
            host=creds["host"],
            database=creds["database"],
            user=creds["user"],
            password=creds["password"]
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cursor = conn.cursor()
        
        print("✅ Подключение к базе данных установлено")
        
        # 1. Принудительно завершаем все зависшие транзакции
        cursor.execute(f"""
            SELECT pg_terminate_backend(pid) 
            FROM pg_stat_activity 
            WHERE datname = '{creds["database"]}' 
            AND pid <> pg_backend_pid()
            AND state IN ('idle in transaction', 'idle in transaction (aborted)')
        """)
        terminated = cursor.rowcount
        print(f"✅ Завершено зависших транзакций: {terminated}")
        
        # 2. Удаляем все проблемные VIEW
        cursor.execute("DROP VIEW IF EXISTS popular_products CASCADE")
        cursor.execute("DROP VIEW IF EXISTS sales_statistics CASCADE")
        print("✅ Проблемные VIEW удалены")
        
        # 3. Восстанавливаем соединения
        cursor.execute("SELECT pg_advisory_unlock_all()")
        print("✅ Все блокировки сняты")
        
        # 4. Пересоздаем базу данных с нуля
        print("\n🔄 Пересоздание базы данных...")
        
        # Закрываем текущее соединение
        cursor.close()
        conn.close()
        
        # Пересоздаем базу
        recreate_database(creds)
        
        print("\n✅ ВОССТАНОВЛЕНИЕ ЗАВЕРШЕНО!")
        print("=" * 60)
        print("Теперь запустите: python app.py")
        
    except Exception as e:
        print(f"❌ Ошибка восстановления: {e}")
        print("Проверьте, правильно ли указаны доступы к БД в переменных окружения.")
        sys.exit(1)

def recreate_database(creds):
    """Полное пересоздание базы данных"""
    try:
        # Подключаемся к системной базе
        sys_conn = psycopg2.connect(
            host=creds["host"],
            database="postgres",
            user=creds["user"],
            password=creds["password"]
        )
        sys_conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        sys_cursor = sys_conn.cursor()
        
        db_name = creds["database"]
        
        # Удаляем старую базу если существует
        sys_cursor.execute(f"""
            SELECT pg_terminate_backend(pg_stat_activity.pid)
            FROM pg_stat_activity
            WHERE pg_stat_activity.datname = '{db_name}'
            AND pid <> pg_backend_pid();
        """)
        
        sys_cursor.execute(f"DROP DATABASE IF EXISTS {db_name}")
        print("✅ Старая база данных удалена")
        
        # Создаем новую базу
        sys_cursor.execute(f"CREATE DATABASE {db_name}")
        print("✅ Новая база данных создана")
        
        sys_cursor.close()
        sys_conn.close()
        
        # Теперь создаем структуру через app.py
        print("🔄 Создание структуры базы...")
        
        # Импортируем и запускаем создание базы
        from app import app, db, create_initial_data
        with app.app_context():
            db.drop_all()
            db.create_all()
            print("✅ Таблицы созданы")
            
            # Безопасное создание данных
            create_initial_data()
            
        print("✅ Данные заполнены")
        
    except Exception as e:
        print(f"❌ Ошибка при пересоздании базы: {e}")
        raise

if __name__ == '__main__':
    emergency_fix()