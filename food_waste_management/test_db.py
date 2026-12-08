import pymysql
from getpass import getpass

try:
    password = getpass("Enter MySQL root password: ")

    connection = pymysql.connect(
        host="localhost",
        port=3306,
        user="root",
        password=password,
        database="food_waste_db"
    )

    print("Successfully connected to MySQL!")
    print("Database: food_waste_db")

    connection.close()

except Exception as e:
    print("Connection failed:", e)