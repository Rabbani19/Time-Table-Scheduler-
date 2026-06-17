import random

class GeneticAlgorithmTimetable:
    def __init__(
        self, population_size=100, mutation_rate=0.1, generations=500, 
        time_slots=None, days=None, rooms=None, lecturers=None, break_slots=None):
        self.population_size = population_size
        self.mutation_rate = mutation_rate
        self.generations = generations
        self.time_slots = time_slots or [
            "8:30-9:25 AM", "9:25-10:20 AM", "10:20-10:40 AM",
            "10:40-11:35 AM", "11:35-12:30 PM", "12:30-1:10 PM",
            "1:10-2:05 PM", "2:05-3:00 PM", "3:00-4:05 PM"
        ]
        self.days = days or ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
        self.rooms = rooms if rooms else []
        self.lecturers = lecturers or []
        self.break_slots = break_slots or ["10:20-10:40 AM", "12:30-1:10 PM"]

    def create_individual(self, departments_data, faculty_availability=None):
        individual = {}
        session_id = 1
        room_assignments = {}
        faculty_assignments = {}
        department_assignments = {}

        all_subjects = []
        for dept in departments_data:
            for subject in dept['subjects']:
                subject['dept_name'] = dept['name']
                all_subjects.append(subject)
        all_subjects.sort(key=lambda x: (x.get('priority', 1), x['hours']), reverse=True)

        for subject in all_subjects:
            department_name = subject['dept_name']
            hours_scheduled = 0
            attempts = 0
            max_attempts = 500

            while hours_scheduled < subject['hours'] and attempts < max_attempts:
                attempts += 1
                available_time_slots = [ts for ts in self.time_slots if ts not in self.break_slots]
                if not available_time_slots:
                    break
                day = random.choice(self.days)
                time_slot = random.choice(available_time_slots)

                # Select suitable rooms
                if subject['type'] == 'Lab':
                    available_rooms = [room for room in self.rooms if room['type'].lower() == 'lab']
                else:
                    available_rooms = [room for room in self.rooms if room['type'].lower() == 'theory']
                if not available_rooms:
                    break
                random.shuffle(available_rooms)
                room_assigned = False

                for room in available_rooms:
                    room_key = (day, time_slot, room['number'])
                    faculty_key = (day, time_slot, subject['faculty'])
                    dept_room_key = (day, time_slot, room['number'], department_name)
                    # Prevent conflicts for this room, faculty, and department+room
                    if room_key in room_assignments or faculty_key in faculty_assignments or dept_room_key in department_assignments:
                        continue
                    session_key = f"{department_name}_{subject['code']}_{day}_{time_slot}_{room['number']}_{session_id}"
                    individual[session_key] = {
                        'id': session_id,
                        'department': department_name,
                        'subject_code': subject['code'],
                        'subject_name': subject['name'],
                        'type': subject['type'],
                        'lecturer': subject['faculty'],
                        'room': room['number'],
                        'day': day,
                        'time_slot': time_slot,
                        'priority': subject.get('priority', 1)
                    }
                    room_assignments[room_key] = session_key
                    faculty_assignments[faculty_key] = session_key
                    department_assignments[dept_room_key] = session_key
                    session_id += 1
                    hours_scheduled += 1
                    room_assigned = True
                    break  # Schedule only one hour for this pass
                if not room_assigned:
                    continue
        return individual

    def create_population(self, departments_data, faculty_availability=None):
        return [self.create_individual(departments_data, faculty_availability) for _ in range(self.population_size)]

    def calculate_fitness(self, individual):
        if not individual:
            return 0
        conflicts = 0
        break_time_violations = 0
        total_sessions = len(individual)
        sessions_list = list(individual.values())
        room_assignments = {}
        faculty_assignments = {}
        department_assignments = {}

        for session in sessions_list:
            if session['time_slot'] in self.break_slots:
                break_time_violations += 1
            room_key = (session['day'], session['time_slot'], session['room'])
            faculty_key = (session['day'], session['time_slot'], session['lecturer'])
            dept_room_key = (session['day'], session['time_slot'], session['room'], session['department'])
            if room_key in room_assignments:
                conflicts += 1
            else:
                room_assignments[room_key] = session
            if faculty_key in faculty_assignments:
                conflicts += 1
            else:
                faculty_assignments[faculty_key] = session
            if dept_room_key in department_assignments:
                conflicts += 1
            else:
                department_assignments[dept_room_key] = session

        if total_sessions == 0:
            return 0
        fitness = 100
        fitness -= conflicts * 50
        fitness -= break_time_violations * 100
        fitness = max(0, fitness)
        available_slots = len([ts for ts in self.time_slots if ts not in self.break_slots]) * len(self.days)
        used_slots = len(set((s['day'], s['time_slot']) for s in sessions_list))
        utilization_bonus = (used_slots / available_slots) * 20 if available_slots > 0 else 0
        final_fitness = min(100, fitness + utilization_bonus)
        return final_fitness

    def select_parents(self, population, fitness_scores):
        selected = []
        for _ in range(2):
            tournament_size = min(3, len(population))
            tournament_indices = random.sample(range(len(population)), tournament_size)
            tournament_fitness = [fitness_scores[i] for i in tournament_indices]
            winner_index = tournament_indices[tournament_fitness.index(max(tournament_fitness))]
            selected.append(population[winner_index])
        return selected

    def crossover(self, parent1, parent2):
        child = {}
        all_sessions = list(parent1.values()) + list(parent2.values())
        random.shuffle(all_sessions)
        room_assignments = {}
        faculty_assignments = {}
        department_assignments = {}
        for session in all_sessions:
            room_key = (session['day'], session['time_slot'], session['room'])
            faculty_key = (session['day'], session['time_slot'], session['lecturer'])
            dept_room_key = (session['day'], session['time_slot'], session['room'], session['department'])
            if room_key in room_assignments or faculty_key in faculty_assignments or dept_room_key in department_assignments:
                continue
            child_key = f"{session['department']}_{session['subject_code']}_{session['day']}_{session['time_slot']}_{session['room']}_{session['id']}"
            child[child_key] = session.copy()
            room_assignments[room_key] = child_key
            faculty_assignments[faculty_key] = child_key
            department_assignments[dept_room_key] = child_key
        return child

    def mutate(self, individual, departments_data):
        if not individual:
            return individual
        mutated = individual.copy()
        if random.random() < self.mutation_rate and mutated:
            session_key = random.choice(list(mutated.keys()))
            session = mutated[session_key]
            other_sessions = {k: v for k, v in mutated.items() if k != session_key}
            room_assignments = {}
            faculty_assignments = {}
            department_assignments = {}
            for key, other_session in other_sessions.items():
                room_key = (other_session['day'], other_session['time_slot'], other_session['room'])
                faculty_key = (other_session['day'], other_session['time_slot'], other_session['lecturer'])
                dept_room_key = (other_session['day'], other_session['time_slot'], other_session['room'], other_session['department'])
                room_assignments[room_key] = other_session
                faculty_assignments[faculty_key] = other_session
                department_assignments[dept_room_key] = other_session
            mutation_type = random.choice(['time', 'room'])
            if mutation_type == 'time':
                available_time_slots = [ts for ts in self.time_slots if ts not in self.break_slots]
                for _ in range(10):
                    new_day = random.choice(self.days)
                    new_time_slot = random.choice(available_time_slots)
                    room_key = (new_day, new_time_slot, session['room'])
                    faculty_key = (new_day, new_time_slot, session['lecturer'])
                    dept_room_key = (new_day, new_time_slot, session['room'], session['department'])
                    if (room_key not in room_assignments and faculty_key not in faculty_assignments and dept_room_key not in department_assignments):
                        session['day'] = new_day
                        session['time_slot'] = new_time_slot
                        break
            elif mutation_type == 'room':
                if session['type'] == 'Lab':
                    available_rooms = [room for room in self.rooms if room['type'].lower() == 'lab']
                else:
                    available_rooms = [room for room in self.rooms if room['type'].lower() == 'theory']
                for new_room in available_rooms:
                    if new_room['number'] == session['room']:
                        continue
                    room_key = (session['day'], session['time_slot'], new_room['number'])
                    dept_room_key = (session['day'], session['time_slot'], new_room['number'], session['department'])
                    if room_key not in room_assignments and dept_room_key not in department_assignments:
                        session['room'] = new_room['number']
                        break
        return mutated

    def evolve(self, departments_data, faculty_availability=None):
        population = self.create_population(departments_data, faculty_availability)
        best_individual = None
        best_fitness = 0
        for generation in range(self.generations):
            fitness_scores = [self.calculate_fitness(ind) for ind in population]
            current_best_fitness = max(fitness_scores)
            current_best_index = fitness_scores.index(current_best_fitness)
            if current_best_fitness > best_fitness:
                best_fitness = current_best_fitness
                best_individual = population[current_best_index]
            new_population = []
            if best_individual:
                new_population.append(best_individual)
            while len(new_population) < self.population_size:
                parents = self.select_parents(population, fitness_scores)
                child = self.crossover(parents[0], parents[1])
                child = self.mutate(child, departments_data)
                new_population.append(child)
            population = new_population
        if not best_individual:
            best_individual = self.create_individual(departments_data, faculty_availability)
            best_fitness = self.calculate_fitness(best_individual)
        return best_individual, best_fitness, {}