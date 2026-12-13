CREATE TABLE IF NOT EXISTS users(
 user_id TEXT PRIMARY KEY NOT NULL, login TEXT NOT NULL UNIQUE,
 password_hash TEXT NOT NULL CHECK(password_hash LIKE '$argon2id$%'),
 gender TEXT CHECK(gender IN ('m','f')), age INTEGER CHECK(age BETWEEN 14 AND 100),
 weight INTEGER CHECK(weight BETWEEN 30 AND 250), height INTEGER CHECK(height BETWEEN 100 AND 250),
 activity_level INTEGER CHECK(activity_level BETWEEN 0 AND 3), goal INTEGER CHECK(goal BETWEEN -1 AND 1),
 mode TEXT CHECK(mode IN ('auto','manual')), daily INTEGER CHECK(daily>0),
 budget INTEGER CHECK(budget BETWEEN 1 AND 10000), groups_json TEXT, daily_targets TEXT);
CREATE TABLE IF NOT EXISTS category(category_id INTEGER PRIMARY KEY,name TEXT UNIQUE NOT NULL,display_order INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS allergen(allergen_id INTEGER PRIMARY KEY,code_name TEXT UNIQUE NOT NULL,display_name TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS user_allergen(user_id TEXT NOT NULL REFERENCES users ON DELETE CASCADE,allergen_id INTEGER NOT NULL REFERENCES allergen,PRIMARY KEY(user_id,allergen_id));
CREATE TABLE IF NOT EXISTS dish(
 dish_id INTEGER PRIMARY KEY,category_id INTEGER NOT NULL REFERENCES category,
 name TEXT UNIQUE NOT NULL,price INTEGER NOT NULL CHECK(price>=0),weight_grams INTEGER NOT NULL CHECK(weight_grams>=0),
 calories INTEGER CHECK(calories>=0),proteins INTEGER CHECK(proteins>=0),fats INTEGER CHECK(fats>=0),carbs INTEGER CHECK(carbs>=0),
 ingredients TEXT NOT NULL,source TEXT NOT NULL,is_available INTEGER NOT NULL CHECK(is_available IN(0,1)));
CREATE TABLE IF NOT EXISTS dish_allergen(dish_id INTEGER NOT NULL REFERENCES dish ON DELETE CASCADE,allergen_id INTEGER NOT NULL REFERENCES allergen,PRIMARY KEY(dish_id,allergen_id));
CREATE TABLE IF NOT EXISTS meal_plan(
 meal_plan_id TEXT PRIMARY KEY NOT NULL,user_id TEXT NOT NULL REFERENCES users,created_at TEXT NOT NULL,
 budget INTEGER NOT NULL CHECK(budget BETWEEN 1 AND 10000),total_price INTEGER NOT NULL CHECK(total_price BETWEEN 0 AND budget),
 total_calories INTEGER NOT NULL,total_proteins INTEGER NOT NULL,total_fats INTEGER NOT NULL,total_carbs INTEGER NOT NULL,
 target_json TEXT NOT NULL,discount INTEGER NOT NULL CHECK(discount>=0), matched INTEGER NOT NULL CHECK(matched=1), deal_name TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS meal_plan_item(
 item_id TEXT PRIMARY KEY NOT NULL,meal_plan_id TEXT NOT NULL REFERENCES meal_plan ON DELETE CASCADE,
 dish_id INTEGER NOT NULL REFERENCES dish,quantity INTEGER NOT NULL CHECK(quantity IN (1,2,3)),
 snapshot TEXT NOT NULL,position_no INTEGER NOT NULL,UNIQUE(meal_plan_id,dish_id));
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY NOT NULL,user_id TEXT NOT NULL REFERENCES users ON DELETE CASCADE,expires BIGINT NOT NULL);
CREATE TABLE IF NOT EXISTS menu_revision(id INTEGER PRIMARY KEY,version TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS user_history ON meal_plan(user_id,created_at);

CREATE TABLE IF NOT EXISTS manual_receipt(
 receipt_id TEXT PRIMARY KEY NOT NULL,user_id TEXT NOT NULL REFERENCES users ON DELETE CASCADE,
 created_at TEXT NOT NULL, snapshot TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS manual_history ON manual_receipt(user_id,created_at);
