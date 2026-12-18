"""Generator for in-domain Pagila pairs verified against PostgreSQL demo database."""
import psycopg
from psycopg.rows import dict_row

conn_url = "postgresql://app_readonly:app_readonly_password@localhost:5432/ask_your_db"

def generate_pagila_pairs() -> list[dict]:
    candidates = []
    
    # 1. Single-table and filter queries on film
    ratings = ['G', 'PG', 'PG-13', 'R', 'NC-17']
    for r in ratings:
        candidates.append({
            "question": f"Show all films with a {r} rating.",
            "sql": f"SELECT title FROM film WHERE rating = '{r}' ORDER BY title;"
        })
        candidates.append({
            "question": f"How many films are rated {r}?",
            "sql": f"SELECT COUNT(*) AS total_films FROM film WHERE rating = '{r}';"
        })
        candidates.append({
            "question": f"What is the average length of films with rating {r}?",
            "sql": f"SELECT ROUND(AVG(length), 2) AS avg_length FROM film WHERE rating = '{r}';"
        })
        candidates.append({
            "question": f"What is the average rental rate of films rated {r}?",
            "sql": f"SELECT ROUND(AVG(rental_rate), 2) AS avg_rate FROM film WHERE rating = '{r}';"
        })
        candidates.append({
            "question": f"Find the longest film rated {r}.",
            "sql": f"SELECT title, length FROM film WHERE rating = '{r}' ORDER BY length DESC LIMIT 1;"
        })
        candidates.append({
            "question": f"Find the shortest film rated {r}.",
            "sql": f"SELECT title, length FROM film WHERE rating = '{r}' ORDER BY length ASC LIMIT 1;"
        })

    rates = [0.99, 1.99, 2.99, 3.99, 4.99]
    for rate in rates:
        candidates.append({
            "question": f"Show all films that cost {rate} to rent.",
            "sql": f"SELECT title FROM film WHERE rental_rate = {rate} ORDER BY title;"
        })
        candidates.append({
            "question": f"How many films have a rental rate of {rate}?",
            "sql": f"SELECT COUNT(*) AS film_count FROM film WHERE rental_rate = {rate};"
        })

    for length in [60, 80, 90, 100, 120, 140]:
        candidates.append({
            "question": f"List films with a running time greater than {length} minutes.",
            "sql": f"SELECT title, length FROM film WHERE length > {length} ORDER BY length DESC;"
        })
        candidates.append({
            "question": f"How many films are longer than {length} minutes?",
            "sql": f"SELECT COUNT(*) AS total_films FROM film WHERE length > {length};"
        })
        candidates.append({
            "question": f"List films with a running time less than {length} minutes.",
            "sql": f"SELECT title, length FROM film WHERE length < {length} ORDER BY length ASC;"
        })

    for limit in [3, 5, 10, 15]:
        candidates.append({
            "question": f"List the top {limit} longest films.",
            "sql": f"SELECT title, length FROM film ORDER BY length DESC LIMIT {limit};"
        })
        candidates.append({
            "question": f"List the top {limit} shortest films.",
            "sql": f"SELECT title, length FROM film ORDER BY length ASC LIMIT {limit};"
        })
        candidates.append({
            "question": f"Show the top {limit} most expensive films to rent.",
            "sql": f"SELECT title, rental_rate FROM film ORDER BY rental_rate DESC LIMIT {limit};"
        })
        candidates.append({
            "question": f"Show the top {limit} cheapest films to rent.",
            "sql": f"SELECT title, rental_rate FROM film ORDER BY rental_rate ASC LIMIT {limit};"
        })

    # Combinations of rating and rate/length
    for r in ['PG', 'G', 'R']:
        for rate in [2.99, 4.99]:
            candidates.append({
                "question": f"Find films rated {r} with a rental rate of {rate}.",
                "sql": f"SELECT title FROM film WHERE rating = '{r}' AND rental_rate = {rate} ORDER BY title;"
            })
            candidates.append({
                "question": f"Show films rated {r} that cost more than {rate} to rent.",
                "sql": f"SELECT title, rental_rate FROM film WHERE rating = '{r}' AND rental_rate > {rate} ORDER BY rental_rate DESC;"
            })

    # 2. Categories & Film Categories
    categories = ['Action', 'Comedy', 'Drama', 'Sci-Fi', 'Foreign', 'Classics']
    for cat in categories:
        candidates.append({
            "question": f"List all films in the {cat} category.",
            "sql": f"SELECT f.title FROM film f JOIN film_category fc ON f.film_id = fc.film_id JOIN category c ON fc.category_id = c.category_id WHERE c.name = '{cat}' ORDER BY f.title;"
        })
        candidates.append({
            "question": f"How many films belong to the {cat} category?",
            "sql": f"SELECT COUNT(f.film_id) AS film_count FROM film f JOIN film_category fc ON f.film_id = fc.film_id JOIN category c ON fc.category_id = c.category_id WHERE c.name = '{cat}';"
        })
        candidates.append({
            "question": f"What is the average length of films in the {cat} category?",
            "sql": f"SELECT ROUND(AVG(f.length), 2) AS avg_length FROM film f JOIN film_category fc ON f.film_id = fc.film_id JOIN category c ON fc.category_id = c.category_id WHERE c.name = '{cat}';"
        })
        candidates.append({
            "question": f"What is the average rental rate for films in {cat}?",
            "sql": f"SELECT ROUND(AVG(f.rental_rate), 2) AS avg_rate FROM film f JOIN film_category fc ON f.film_id = fc.film_id JOIN category c ON fc.category_id = c.category_id WHERE c.name = '{cat}';"
        })
        candidates.append({
            "question": f"Show the longest film in the {cat} category.",
            "sql": f"SELECT f.title, f.length FROM film f JOIN film_category fc ON f.film_id = fc.film_id JOIN category c ON fc.category_id = c.category_id WHERE c.name = '{cat}' ORDER BY f.length DESC LIMIT 1;"
        })

    # 3. Actors & Film Actors
    letters = ['A', 'B', 'C', 'D', 'E', 'J', 'M', 'R', 'S']
    for l in letters:
        candidates.append({
            "question": f"Find all actors whose first name starts with '{l}'.",
            "sql": f"SELECT first_name, last_name FROM actor WHERE first_name LIKE '{l}%' ORDER BY first_name, last_name;"
        })
        candidates.append({
            "question": f"Find all actors whose last name starts with '{l}'.",
            "sql": f"SELECT first_name, last_name FROM actor WHERE last_name LIKE '{l}%' ORDER BY last_name, first_name;"
        })

    for num in [2, 3, 5]:
        candidates.append({
            "question": f"Which actors have appeared in more than {num} films?",
            "sql": f"SELECT a.first_name, a.last_name, COUNT(fa.film_id) AS film_count FROM actor a JOIN film_actor fa ON a.actor_id = fa.actor_id GROUP BY a.actor_id, a.first_name, a.last_name HAVING COUNT(fa.film_id) > {num} ORDER BY film_count DESC;"
        })
        candidates.append({
            "question": f"Which actors have appeared in at least {num} films?",
            "sql": f"SELECT a.first_name, a.last_name, COUNT(fa.film_id) AS film_count FROM actor a JOIN film_actor fa ON a.actor_id = fa.actor_id GROUP BY a.actor_id, a.first_name, a.last_name HAVING COUNT(fa.film_id) >= {num} ORDER BY film_count DESC;"
        })

    # 4. Stores, Inventory, Staff
    for s_id in [1, 2]:
        candidates.append({
            "question": f"How many items of inventory are in store {s_id}?",
            "sql": f"SELECT COUNT(*) AS total_inventory FROM inventory WHERE store_id = {s_id};"
        })
        candidates.append({
            "question": f"How many distinct films are stocked in store {s_id}?",
            "sql": f"SELECT COUNT(DISTINCT film_id) AS distinct_films FROM inventory WHERE store_id = {s_id};"
        })
        candidates.append({
            "question": f"List staff members working at store {s_id}.",
            "sql": f"SELECT first_name, last_name, email FROM staff WHERE store_id = {s_id} ORDER BY last_name;"
        })
        candidates.append({
            "question": f"How many customers are registered at store {s_id}?",
            "sql": f"SELECT COUNT(*) AS customer_count FROM customer WHERE store_id = {s_id};"
        })
        candidates.append({
            "question": f"Show active customers registered at store {s_id}.",
            "sql": f"SELECT first_name, last_name, email FROM customer WHERE store_id = {s_id} AND active = true ORDER BY last_name;"
        })
        candidates.append({
            "question": f"What is the total revenue collected by staff at store {s_id}?",
            "sql": f"SELECT SUM(p.amount) AS total_revenue FROM payment p JOIN staff s ON p.staff_id = s.staff_id WHERE s.store_id = {s_id};"
        })

    # 5. Customers & Rentals & Payments
    for amt in [2.99, 4.99, 6.99]:
        candidates.append({
            "question": f"Show all payments with an amount of {amt}.",
            "sql": f"SELECT payment_id, amount, payment_date FROM payment WHERE amount = {amt} ORDER BY payment_date;"
        })
        candidates.append({
            "question": f"How many payments were made for an amount of {amt}?",
            "sql": f"SELECT COUNT(*) AS payment_count FROM payment WHERE amount = {amt};"
        })

    candidates.append({
        "question": "What is the average payment amount across all transactions?",
        "sql": "SELECT ROUND(AVG(amount), 2) AS avg_payment FROM payment;"
    })
    candidates.append({
        "question": "What is the total revenue from all payments?",
        "sql": "SELECT SUM(amount) AS total_revenue FROM payment;"
    })
    candidates.append({
        "question": "What is the maximum payment amount recorded?",
        "sql": "SELECT MAX(amount) AS max_amount FROM payment;"
    })
    candidates.append({
        "question": "What is the minimum payment amount recorded?",
        "sql": "SELECT MIN(amount) AS min_amount FROM payment;"
    })
    candidates.append({
        "question": "Show the number of payments processed by each staff member.",
        "sql": "SELECT s.first_name, s.last_name, COUNT(p.payment_id) AS payment_count FROM staff s JOIN payment p ON s.staff_id = p.staff_id GROUP BY s.staff_id, s.first_name, s.last_name ORDER BY payment_count DESC;"
    })
    candidates.append({
        "question": "Show total revenue collected by each staff member.",
        "sql": "SELECT s.first_name, s.last_name, SUM(p.amount) AS total_revenue FROM staff s JOIN payment p ON s.staff_id = p.staff_id GROUP BY s.staff_id, s.first_name, s.last_name ORDER BY total_revenue DESC;"
    })
    candidates.append({
        "question": "List the top 10 customers by total payment amount.",
        "sql": "SELECT c.first_name, c.last_name, SUM(p.amount) AS total_spent FROM customer c JOIN payment p ON c.customer_id = p.customer_id GROUP BY c.customer_id, c.first_name, c.last_name ORDER BY total_spent DESC LIMIT 10;"
    })
    candidates.append({
        "question": "List the top 10 customers by number of rentals.",
        "sql": "SELECT c.first_name, c.last_name, COUNT(r.rental_id) AS rental_count FROM customer c JOIN rental r ON c.customer_id = r.customer_id GROUP BY c.customer_id, c.first_name, c.last_name ORDER BY rental_count DESC LIMIT 10;"
    })
    candidates.append({
        "question": "Show the total number of rentals per store.",
        "sql": "SELECT s.store_id, COUNT(r.rental_id) AS total_rentals FROM store s JOIN staff st ON s.store_id = st.store_id JOIN rental r ON st.staff_id = r.staff_id GROUP BY s.store_id ORDER BY s.store_id;"
    })
    candidates.append({
        "question": "Show the total revenue per category.",
        "sql": "SELECT c.name AS category, SUM(p.amount) AS revenue FROM category c JOIN film_category fc ON c.category_id = fc.category_id JOIN film f ON fc.film_id = f.film_id JOIN inventory i ON f.film_id = i.film_id JOIN rental r ON i.inventory_id = r.inventory_id JOIN payment p ON r.rental_id = p.rental_id GROUP BY c.name ORDER BY revenue DESC;"
    })
    candidates.append({
        "question": "Show the top 5 most rented films.",
        "sql": "SELECT f.title, COUNT(r.rental_id) AS rental_count FROM film f JOIN inventory i ON f.film_id = i.film_id JOIN rental r ON i.inventory_id = r.inventory_id GROUP BY f.film_id, f.title ORDER BY rental_count DESC LIMIT 5;"
    })
    candidates.append({
        "question": "Show the top 5 highest grossing films.",
        "sql": "SELECT f.title, SUM(p.amount) AS total_revenue FROM film f JOIN inventory i ON f.film_id = i.film_id JOIN rental r ON i.inventory_id = r.inventory_id JOIN payment p ON r.rental_id = p.rental_id GROUP BY f.film_id, f.title ORDER BY total_revenue DESC LIMIT 5;"
    })
    candidates.append({
        "question": "List all countries and the number of cities in each.",
        "sql": "SELECT co.country, COUNT(ci.city_id) AS city_count FROM country co JOIN city ci ON co.country_id = ci.country_id GROUP BY co.country ORDER BY city_count DESC, co.country;"
    })
    candidates.append({
        "question": "List all cities and their country names.",
        "sql": "SELECT ci.city, co.country FROM city ci JOIN country co ON ci.country_id = co.country_id ORDER BY co.country, ci.city;"
    })
    candidates.append({
        "question": "Show the total number of customers per country.",
        "sql": "SELECT co.country, COUNT(c.customer_id) AS customer_count FROM country co JOIN city ci ON co.country_id = ci.country_id JOIN address a ON ci.city_id = a.city_id JOIN customer c ON a.address_id = c.address_id GROUP BY co.country ORDER BY customer_count DESC;"
    })
    candidates.append({
        "question": "Show the number of customers per city.",
        "sql": "SELECT ci.city, COUNT(c.customer_id) AS customer_count FROM city ci JOIN address a ON ci.city_id = a.city_id JOIN customer c ON a.address_id = c.address_id GROUP BY ci.city ORDER BY customer_count DESC;"
    })
    candidates.append({
        "question": "Which films have a replacement cost greater than 20?",
        "sql": "SELECT title, replacement_cost FROM film WHERE replacement_cost > 20 ORDER BY replacement_cost DESC;"
    })
    candidates.append({
        "question": "What is the average replacement cost of films?",
        "sql": "SELECT ROUND(AVG(replacement_cost), 2) AS avg_replacement_cost FROM film;"
    })
    candidates.append({
        "question": "Show the number of films released in each release year.",
        "sql": "SELECT release_year, COUNT(*) AS film_count FROM film GROUP BY release_year ORDER BY release_year;"
    })
    candidates.append({
        "question": "List all unique languages in the database.",
        "sql": "SELECT DISTINCT name FROM language ORDER BY name;"
    })
    candidates.append({
        "question": "How many active customers are in the database?",
        "sql": "SELECT COUNT(*) AS active_customers FROM customer WHERE active = true;"
    })
    candidates.append({
        "question": "How many inactive customers are in the database?",
        "sql": "SELECT COUNT(*) AS inactive_customers FROM customer WHERE active = false;"
    })
    candidates.append({
        "question": "Show the number of rentals by month.",
        "sql": "SELECT DATE_TRUNC('month', rental_date) AS rental_month, COUNT(*) AS total_rentals FROM rental GROUP BY rental_month ORDER BY rental_month;"
    })
    candidates.append({
        "question": "Show total revenue by month.",
        "sql": "SELECT DATE_TRUNC('month', payment_date) AS payment_month, SUM(amount) AS total_revenue FROM payment GROUP BY payment_month ORDER BY payment_month;"
    })
    candidates.append({
        "question": "Find all customers whose first name is 'MARY'.",
        "sql": "SELECT first_name, last_name, email FROM customer WHERE first_name = 'MARY';"
    })
    candidates.append({
        "question": "Find all customers whose last name is 'SMITH'.",
        "sql": "SELECT first_name, last_name, email FROM customer WHERE last_name = 'SMITH';"
    })
    candidates.append({
        "question": "Which films have 'Action' as their special feature?",
        "sql": "SELECT title, special_features FROM film WHERE special_features LIKE '%Action%' ORDER BY title;"
    })
    candidates.append({
        "question": "Show all distinct film ratings available.",
        "sql": "SELECT DISTINCT rating FROM film ORDER BY rating;"
    })
    candidates.append({
        "question": "Count the number of rentals for which return date is recorded.",
        "sql": "SELECT COUNT(*) AS returned_rentals FROM rental WHERE return_date IS NOT NULL;"
    })
    candidates.append({
        "question": "Count the number of rentals that have not been returned yet.",
        "sql": "SELECT COUNT(*) AS unreturned_rentals FROM rental WHERE return_date IS NULL;"
    })
    candidates.append({
        "question": "Show films with rental duration greater than 5 days.",
        "sql": "SELECT title, rental_duration FROM film WHERE rental_duration > 5 ORDER BY rental_duration DESC, title;"
    })
    candidates.append({
        "question": "What is the average rental duration across all films?",
        "sql": "SELECT ROUND(AVG(rental_duration), 2) AS avg_duration FROM film;"
    })

    return candidates

if __name__ == "__main__":
    candidates = generate_pagila_pairs()
    print(f"Total candidate pairs generated: {len(candidates)}")
    
    # Verify execution against DB and keep only non-empty
    valid_pairs = []
    with psycopg.connect(conn_url, row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            for c in candidates:
                try:
                    cur.execute(c["sql"])
                    rows = cur.fetchall()
                    if rows and len(rows) > 0:
                        valid_pairs.append(c)
                except Exception as e:
                    pass
                    
    print(f"Valid and non-empty pairs: {len(valid_pairs)}")

