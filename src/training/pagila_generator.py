"""Generate 350+ valid, non-empty Pagila training queries verified against PostgreSQL."""
from __future__ import annotations

import psycopg
from psycopg.rows import dict_row

CONN_URL = "postgresql://app_readonly:app_readonly_password@localhost:5432/ask_your_db"

def build_candidates() -> list[dict]:
    c = []
    
    # --- 1. FILMS ---
    # Ratings
    for r in ['G', 'PG', 'PG-13', 'R', 'NC-17']:
        c.append({"question": f"Show all films with a {r} rating.", "sql": f"SELECT title FROM film WHERE rating = '{r}' ORDER BY title;"})
        c.append({"question": f"How many films are rated {r}?", "sql": f"SELECT COUNT(*) AS total_films FROM film WHERE rating = '{r}';"})
        c.append({"question": f"What is the average length of films with rating {r}?", "sql": f"SELECT ROUND(AVG(length), 2) AS avg_length FROM film WHERE rating = '{r}';"})
        c.append({"question": f"What is the average rental rate of films rated {r}?", "sql": f"SELECT ROUND(AVG(rental_rate), 2) AS avg_rate FROM film WHERE rating = '{r}';"})
        c.append({"question": f"Find the longest film rated {r}.", "sql": f"SELECT title, length FROM film WHERE rating = '{r}' ORDER BY length DESC LIMIT 1;"})
        c.append({"question": f"Find the shortest film rated {r}.", "sql": f"SELECT title, length FROM film WHERE rating = '{r}' ORDER BY length ASC LIMIT 1;"})
        c.append({"question": f"Show the top 3 longest {r} films.", "sql": f"SELECT title, length FROM film WHERE rating = '{r}' ORDER BY length DESC LIMIT 3;"})

    # Rental rates
    for rate in [0.99, 1.99, 2.99, 3.99, 4.99]:
        c.append({"question": f"Show all films that cost {rate} to rent.", "sql": f"SELECT title FROM film WHERE rental_rate = {rate} ORDER BY title;"})
        c.append({"question": f"How many films have a rental rate of {rate}?", "sql": f"SELECT COUNT(*) AS film_count FROM film WHERE rental_rate = {rate};"})
        c.append({"question": f"List films with a rental rate greater than {rate}.", "sql": f"SELECT title, rental_rate FROM film WHERE rental_rate > {rate} ORDER BY rental_rate DESC, title;"})
        c.append({"question": f"List films with a rental rate less than or equal to {rate}.", "sql": f"SELECT title, rental_rate FROM film WHERE rental_rate <= {rate} ORDER BY rental_rate ASC, title;"})

    # Lengths
    for length_min in [60, 75, 85, 95, 110, 125, 140]:
        c.append({"question": f"List films with a running time greater than {length_min} minutes.", "sql": f"SELECT title, length FROM film WHERE length > {length_min} ORDER BY length DESC, title;"})
        c.append({"question": f"How many films are longer than {length_min} minutes?", "sql": f"SELECT COUNT(*) AS total_films FROM film WHERE length > {length_min};"})
        c.append({"question": f"List films with a running time less than {length_min} minutes.", "sql": f"SELECT title, length FROM film WHERE length < {length_min} ORDER BY length ASC, title;"})

    # Limits
    for k in [3, 5, 8, 10]:
        c.append({"question": f"List the top {k} longest films.", "sql": f"SELECT title, length FROM film ORDER BY length DESC LIMIT {k};"})
        c.append({"question": f"List the top {k} shortest films.", "sql": f"SELECT title, length FROM film ORDER BY length ASC LIMIT {k};"})
        c.append({"question": f"Show the top {k} most expensive films to rent.", "sql": f"SELECT title, rental_rate FROM film ORDER BY rental_rate DESC, title LIMIT {k};"})
        c.append({"question": f"Show the top {k} cheapest films to rent.", "sql": f"SELECT title, rental_rate FROM film ORDER BY rental_rate ASC, title LIMIT {k};"})

    # Rental durations
    for d in [3, 4, 5, 6, 7]:
        c.append({"question": f"List films with a rental duration of {d} days.", "sql": f"SELECT title FROM film WHERE rental_duration = {d} ORDER BY title;"})
        c.append({"question": f"How many films have a rental duration of {d} days?", "sql": f"SELECT COUNT(*) AS count_films FROM film WHERE rental_duration = {d};"})

    # --- 2. CATEGORIES ---
    cats = ['Action', 'Comedy', 'Drama', 'Sci-Fi', 'Foreign', 'Classics']
    for cat in cats:
        c.append({"question": f"List all films in the {cat} category.", "sql": f"SELECT f.title FROM film f JOIN film_category fc ON f.film_id = fc.film_id JOIN category c ON fc.category_id = c.category_id WHERE c.name = '{cat}' ORDER BY f.title;"})
        c.append({"question": f"How many films belong to the {cat} category?", "sql": f"SELECT COUNT(f.film_id) AS film_count FROM film f JOIN film_category fc ON f.film_id = fc.film_id JOIN category c ON fc.category_id = c.category_id WHERE c.name = '{cat}';"})
        c.append({"question": f"What is the average length of films in the {cat} category?", "sql": f"SELECT ROUND(AVG(f.length), 2) AS avg_length FROM film f JOIN film_category fc ON f.film_id = fc.film_id JOIN category c ON fc.category_id = c.category_id WHERE c.name = '{cat}';"})
        c.append({"question": f"What is the average rental rate for films in {cat}?", "sql": f"SELECT ROUND(AVG(f.rental_rate), 2) AS avg_rate FROM film f JOIN film_category fc ON f.film_id = fc.film_id JOIN category c ON fc.category_id = c.category_id WHERE c.name = '{cat}';"})
        c.append({"question": f"Show the longest film in the {cat} category.", "sql": f"SELECT f.title, f.length FROM film f JOIN film_category fc ON f.film_id = fc.film_id JOIN category c ON fc.category_id = c.category_id WHERE c.name = '{cat}' ORDER BY f.length DESC LIMIT 1;"})
        c.append({"question": f"Show the shortest film in the {cat} category.", "sql": f"SELECT f.title, f.length FROM film f JOIN film_category fc ON f.film_id = fc.film_id JOIN category c ON fc.category_id = c.category_id WHERE c.name = '{cat}' ORDER BY f.length ASC LIMIT 1;"})

    # --- 3. ACTORS ---
    for letter in ['A', 'B', 'C', 'D', 'E', 'G', 'H', 'J', 'K', 'L', 'M', 'P', 'R', 'S', 'T', 'W']:
        c.append({"question": f"Find all actors whose first name starts with '{letter}'.", "sql": f"SELECT first_name, last_name FROM actor WHERE first_name LIKE '{letter}%' ORDER BY first_name, last_name;"})
        c.append({"question": f"Find all actors whose last name starts with '{letter}'.", "sql": f"SELECT first_name, last_name FROM actor WHERE last_name LIKE '{letter}%' ORDER BY last_name, first_name;"})

    for n in [1, 2, 3, 4, 5]:
        c.append({"question": f"Which actors have appeared in more than {n} films?", "sql": f"SELECT a.first_name, a.last_name, COUNT(fa.film_id) AS film_count FROM actor a JOIN film_actor fa ON a.actor_id = fa.actor_id GROUP BY a.actor_id, a.first_name, a.last_name HAVING COUNT(fa.film_id) > {n} ORDER BY film_count DESC, a.last_name;"})
        c.append({"question": f"Which actors have appeared in at least {n} films?", "sql": f"SELECT a.first_name, a.last_name, COUNT(fa.film_id) AS film_count FROM actor a JOIN film_actor fa ON a.actor_id = fa.actor_id GROUP BY a.actor_id, a.first_name, a.last_name HAVING COUNT(fa.film_id) >= {n} ORDER BY film_count DESC, a.last_name;"})

    # Actors by actor_id
    for aid in range(1, 16):
        c.append({"question": f"List all films featuring actor with ID {aid}.", "sql": f"SELECT f.title FROM film f JOIN film_actor fa ON f.film_id = fa.film_id WHERE fa.actor_id = {aid} ORDER BY f.title;"})
        c.append({"question": f"How many films does actor with ID {aid} appear in?", "sql": f"SELECT COUNT(film_id) AS film_count FROM film_actor WHERE actor_id = {aid};"})

    # --- 4. STORES, STAFF, INVENTORY ---
    for sid in [1, 2]:
        c.append({"question": f"How many items of inventory are in store {sid}?", "sql": f"SELECT COUNT(*) AS total_inventory FROM inventory WHERE store_id = {sid};"})
        c.append({"question": f"How many distinct films are stocked in store {sid}?", "sql": f"SELECT COUNT(DISTINCT film_id) AS distinct_films FROM inventory WHERE store_id = {sid};"})
        c.append({"question": f"List staff members working at store {sid}.", "sql": f"SELECT first_name, last_name, email FROM staff WHERE store_id = {sid} ORDER BY last_name;"})
        c.append({"question": f"How many customers are registered at store {sid}?", "sql": f"SELECT COUNT(*) AS customer_count FROM customer WHERE store_id = {sid};"})
        c.append({"question": f"Show active customers registered at store {sid}.", "sql": f"SELECT first_name, last_name, email FROM customer WHERE store_id = {sid} AND active = true ORDER BY last_name;"})
        c.append({"question": f"What is the total revenue collected by staff at store {sid}?", "sql": f"SELECT SUM(p.amount) AS total_revenue FROM payment p JOIN staff s ON p.staff_id = s.staff_id WHERE s.store_id = {sid};"})
        c.append({"question": f"Show the number of rentals handled at store {sid}.", "sql": f"SELECT COUNT(r.rental_id) AS rental_count FROM rental r JOIN staff s ON r.staff_id = s.staff_id WHERE s.store_id = {sid};"})

    # --- 5. CUSTOMERS, PAYMENTS & RENTALS ---
    for cid in range(1, 31):
        c.append({"question": f"Show all rental records for customer {cid}.", "sql": f"SELECT rental_id, rental_date, return_date FROM rental WHERE customer_id = {cid} ORDER BY rental_date DESC;"})
        c.append({"question": f"How many rentals has customer {cid} made?", "sql": f"SELECT COUNT(*) AS rental_count FROM rental WHERE customer_id = {cid};"})
        c.append({"question": f"What is the total payment amount made by customer {cid}?", "sql": f"SELECT SUM(amount) AS total_paid FROM payment WHERE customer_id = {cid};"})
        c.append({"question": f"List all payments made by customer {cid}.", "sql": f"SELECT payment_id, amount, payment_date FROM payment WHERE customer_id = {cid} ORDER BY payment_date;"})

    # --- 6. AGGREGATES, DATES, ADVANCED JOINS ---
    c.append({"question": "What is the average payment amount across all transactions?", "sql": "SELECT ROUND(AVG(amount), 2) AS avg_payment FROM payment;"})
    c.append({"question": "What is the total revenue from all payments?", "sql": "SELECT SUM(amount) AS total_revenue FROM payment;"})
    c.append({"question": "What is the maximum payment amount recorded?", "sql": "SELECT MAX(amount) AS max_amount FROM payment;"})
    c.append({"question": "What is the minimum payment amount recorded?", "sql": "SELECT MIN(amount) AS min_amount FROM payment;"})
    c.append({"question": "Show the number of payments processed by each staff member.", "sql": "SELECT s.first_name, s.last_name, COUNT(p.payment_id) AS payment_count FROM staff s JOIN payment p ON s.staff_id = p.staff_id GROUP BY s.staff_id, s.first_name, s.last_name ORDER BY payment_count DESC;"})
    c.append({"question": "Show total revenue collected by each staff member.", "sql": "SELECT s.first_name, s.last_name, SUM(p.amount) AS total_revenue FROM staff s JOIN payment p ON s.staff_id = p.staff_id GROUP BY s.staff_id, s.first_name, s.last_name ORDER BY total_revenue DESC;"})
    c.append({"question": "List the top 10 customers by total payment amount.", "sql": "SELECT c.first_name, c.last_name, SUM(p.amount) AS total_spent FROM customer c JOIN payment p ON c.customer_id = p.customer_id GROUP BY c.customer_id, c.first_name, c.last_name ORDER BY total_spent DESC LIMIT 10;"})
    c.append({"question": "List the top 10 customers by number of rentals.", "sql": "SELECT c.first_name, c.last_name, COUNT(r.rental_id) AS rental_count FROM customer c JOIN rental r ON c.customer_id = r.customer_id GROUP BY c.customer_id, c.first_name, c.last_name ORDER BY rental_count DESC LIMIT 10;"})
    c.append({"question": "Show the total number of rentals per store.", "sql": "SELECT s.store_id, COUNT(r.rental_id) AS total_rentals FROM store s JOIN staff st ON s.store_id = st.store_id JOIN rental r ON st.staff_id = r.staff_id GROUP BY s.store_id ORDER BY s.store_id;"})
    c.append({"question": "Show the total revenue per category.", "sql": "SELECT c.name AS category, SUM(p.amount) AS revenue FROM category c JOIN film_category fc ON c.category_id = fc.category_id JOIN film f ON fc.film_id = f.film_id JOIN inventory i ON f.film_id = i.film_id JOIN rental r ON i.inventory_id = r.inventory_id JOIN payment p ON r.rental_id = p.rental_id GROUP BY c.name ORDER BY revenue DESC;"})
    c.append({"question": "Show the top 5 most rented films.", "sql": "SELECT f.title, COUNT(r.rental_id) AS rental_count FROM film f JOIN inventory i ON f.film_id = i.film_id JOIN rental r ON i.inventory_id = r.inventory_id GROUP BY f.film_id, f.title ORDER BY rental_count DESC LIMIT 5;"})
    c.append({"question": "Show the top 5 highest grossing films.", "sql": "SELECT f.title, SUM(p.amount) AS total_revenue FROM film f JOIN inventory i ON f.film_id = i.film_id JOIN rental r ON i.inventory_id = r.inventory_id JOIN payment p ON r.rental_id = p.rental_id GROUP BY f.film_id, f.title ORDER BY total_revenue DESC LIMIT 5;"})
    c.append({"question": "List all countries and the number of cities in each.", "sql": "SELECT co.country, COUNT(ci.city_id) AS city_count FROM country co JOIN city ci ON co.country_id = ci.country_id GROUP BY co.country ORDER BY city_count DESC, co.country;"})
    c.append({"question": "List all cities and their country names.", "sql": "SELECT ci.city, co.country FROM city ci JOIN country co ON ci.country_id = co.country_id ORDER BY co.country, ci.city;"})
    c.append({"question": "Show the total number of customers per country.", "sql": "SELECT co.country, COUNT(c.customer_id) AS customer_count FROM country co JOIN city ci ON co.country_id = ci.country_id JOIN address a ON ci.city_id = a.city_id JOIN customer c ON a.address_id = c.address_id GROUP BY co.country ORDER BY customer_count DESC;"})
    c.append({"question": "Show the number of customers per city.", "sql": "SELECT ci.city, COUNT(c.customer_id) AS customer_count FROM city ci JOIN address a ON ci.city_id = a.city_id JOIN customer c ON a.address_id = c.address_id GROUP BY ci.city ORDER BY customer_count DESC;"})
    c.append({"question": "Which films have a replacement cost greater than 20?", "sql": "SELECT title, replacement_cost FROM film WHERE replacement_cost > 20 ORDER BY replacement_cost DESC, title;"})
    c.append({"question": "What is the average replacement cost of films?", "sql": "SELECT ROUND(AVG(replacement_cost), 2) AS avg_replacement_cost FROM film;"})
    c.append({"question": "Show the number of films released in each release year.", "sql": "SELECT release_year, COUNT(*) AS film_count FROM film GROUP BY release_year ORDER BY release_year;"})
    c.append({"question": "List all unique languages in the database.", "sql": "SELECT DISTINCT name FROM language ORDER BY name;"})
    c.append({"question": "How many active customers are in the database?", "sql": "SELECT COUNT(*) AS active_customers FROM customer WHERE active = true;"})
    c.append({"question": "How many inactive customers are in the database?", "sql": "SELECT COUNT(*) AS inactive_customers FROM customer WHERE active = false;"})
    c.append({"question": "Show the number of rentals by month.", "sql": "SELECT DATE_TRUNC('month', rental_date) AS rental_month, COUNT(*) AS total_rentals FROM rental GROUP BY rental_month ORDER BY rental_month;"})
    c.append({"question": "Show total revenue by month.", "sql": "SELECT DATE_TRUNC('month', payment_date) AS payment_month, SUM(amount) AS total_revenue FROM payment GROUP BY payment_month ORDER BY payment_month;"})
    c.append({"question": "Show all distinct film ratings available.", "sql": "SELECT DISTINCT rating FROM film ORDER BY rating;"})
    c.append({"question": "Count the number of rentals for which return date is recorded.", "sql": "SELECT COUNT(*) AS returned_rentals FROM rental WHERE return_date IS NOT NULL;"})
    c.append({"question": "Count the number of rentals that have not been returned yet.", "sql": "SELECT COUNT(*) AS unreturned_rentals FROM rental WHERE return_date IS NULL;"})
    c.append({"question": "Show films with rental duration greater than 5 days.", "sql": "SELECT title, rental_duration FROM film WHERE rental_duration > 5 ORDER BY rental_duration DESC, title;"})
    c.append({"question": "What is the average rental duration across all films?", "sql": "SELECT ROUND(AVG(rental_duration), 2) AS avg_duration FROM film;"})

    return c

def get_verified_pagila_pairs() -> list[dict]:
    candidates = build_candidates()
    verified = []
    with psycopg.connect(CONN_URL, autocommit=True, row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            for item in candidates:
                try:
                    cur.execute(item["sql"])
                    rows = cur.fetchall()
                    if rows and len(rows) > 0:
                        verified.append(item)
                except Exception:
                    pass
    return verified

if __name__ == "__main__":
    pairs = get_verified_pagila_pairs()
    print(f"Verified Pagila pairs with non-empty results: {len(pairs)}")
