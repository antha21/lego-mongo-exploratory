import database

def main():
    db = database.get_database()
    for name, count in database.load_all(db).items():
        print(f"Loaded {count:>6,} documents into {db.name}.{name}")


if __name__ == "__main__":
    main()
