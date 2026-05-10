import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import sys

def emergency_fix():
    """Экстренное восстановление базы данных"""
    print("🚨 ЗАПУСК ЭКСТРЕННОГО ВОССТАНОВЛЕНИЯ БАЗЫ ДАННЫХ")
    print("=" * 60)
    
    try:
        # Подключаемся к PostgreSQL без транзакций
        conn = psycopg2.connect(
            host="localhost",
            database="belazpart",
            user="postgres",
            password="Enatan2023"
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cursor = conn.cursor()
        
        print("✅ Подключение к базе данных установлено")
        
        # 1. Принудительно завершаем все зависшие транзакции
        cursor.execute("""
            SELECT pg_terminate_backend(pid) 
            FROM pg_stat_activity 
            WHERE datname = 'belazpart' 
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
        recreate_database()
        
        print("\n✅ ВОССТАНОВЛЕНИЕ ЗАВЕРШЕНО!")
        print("=" * 60)
        print("Теперь запустите: python app.py")
        
    except Exception as e:
        print(f"❌ Ошибка восстановления: {e}")
        sys.exit(1)

def recreate_database():
    """Полное пересоздание базы данных"""
    try:
        # Подключаемся к системной базе
        sys_conn = psycopg2.connect(
            host="localhost",
            database="postgres",
            user="postgres",
            password="Enatan2023"
        )
        sys_conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        sys_cursor = sys_conn.cursor()
        
        # Удаляем старую базу если существует
        sys_cursor.execute("""
            SELECT pg_terminate_backend(pg_stat_activity.pid)
            FROM pg_stat_activity
            WHERE pg_stat_activity.datname = 'belazpart'
            AND pid <> pg_backend_pid();
        """)
        
        sys_cursor.execute("DROP DATABASE IF EXISTS belazpart")
        print("✅ Старая база данных удалена")
        
        # Создаем новую базу
        sys_cursor.execute("CREATE DATABASE belazpart")
        print("✅ Новая база данных создана")
        
        sys_cursor.close()
        sys_conn.close()
        
        # Теперь создаем структуру через app.py
        import subprocess
        print("🔄 Создание структуры базы...")
        
        # Импортируем и запускаем создание базы
        from app import app, db, create_initial_data_safe
        with app.app_context():
            db.drop_all()
            db.create_all()
            print("✅ Таблицы созданы")
            
            # Безопасное создание данных
            create_initial_data_safe()
            
        print("✅ Данные заполнены")
        
    except Exception as e:
        print(f"❌ Ошибка при пересоздании базы: {e}")
        raise

if __name__ == '__main__':
    emergency_fix()