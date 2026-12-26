CREATE TABLE IF NOT EXISTS batches(day date PRIMARY KEY, fingerprint text NOT NULL);
CREATE TABLE IF NOT EXISTS customers(id int PRIMARY KEY, name text NOT NULL, do_not_call boolean NOT NULL DEFAULT false);
CREATE TABLE IF NOT EXISTS technicians(name text PRIMARY KEY);
CREATE TABLE IF NOT EXISTS visits(
 day date REFERENCES batches, customer int REFERENCES customers, original_slot int,
 status text NOT NULL, reason text NOT NULL, PRIMARY KEY(day,customer));
CREATE TABLE IF NOT EXISTS waiting_list(
 day date, customer int, preferred int NOT NULL, position int NOT NULL,
 PRIMARY KEY(day,customer), UNIQUE(day,position), FOREIGN KEY(day,customer) REFERENCES visits);
CREATE TABLE IF NOT EXISTS responses(
 day date, customer int, key text NOT NULL, reply text NOT NULL, question text NOT NULL,
 PRIMARY KEY(day,customer), FOREIGN KEY(day,customer) REFERENCES visits);
CREATE TABLE IF NOT EXISTS schedule(
 day date, technician text REFERENCES technicians, slot int CHECK(slot IN (9,11,14,16)),
 customer int NOT NULL, PRIMARY KEY(day,technician,slot), UNIQUE(day,customer),
 FOREIGN KEY(day,customer) REFERENCES visits);
CREATE TABLE IF NOT EXISTS outbox(
 day date, customer int, payload jsonb NOT NULL, sent boolean NOT NULL DEFAULT false,
 PRIMARY KEY(day,customer), FOREIGN KEY(day,customer) REFERENCES visits);
