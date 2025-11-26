#! /usr/bin/env python3

'''
Random Maze Generator
Makes use of a radomized version of Kruskal's Minimum Spanning Tree (MST) 
algorithm to generate a randomized mazes!
	@author: Paul Miller (github.com/138paulmiller)
'''

import os, sys, random, time, threading
# defined in disjointSet.py
import disjointSet as ds

class Maze:
	# static variables
	# Directions to move the player. 
	# Note, up and down are reversed (visual up and down not grid coordinates)	
	UP = (0, -1)
	DOWN = (0, 1)
	LEFT = (-1, 0)
	RIGHT = (1,0)

	def __init__(self, width, height, seed, symbols=None):
		''' 
		Default constructor to create an widthXheight maze
		@params 
			width(int)	: number of columns
			height(int)	: number of rows
			seed(float)	: number to seed RNG
			symbols(dict)	: used to modify maze symbols and colors
						settings{
							start, end, start_color, end_color, : start and end symbols and colors
							wall_v, wall_h, wall_c, wall_color, : vertical,horizontal and corner wall symbols and colors 
							head, tail, head_color, tail_color   : player head and trail symbols and colors
							enemy, enemy_color, enemy_bg_color : enemy symbol and colors
							*_bg_color, : substitute _color with bg_color to set background colors 
		@return														
			Maze	: constructed object
		''' 
		assert width > 0; assert height > 0
		self.init_symbols(symbols)
		self.time_taken = False
		self.timer_thread = None
		self.is_moving = True # used as a semaphore for the update time thread
		self.width = width
		self.height = height
		self.seed = seed
		self.path = [] # current path taken
		self.player = (0,0) # players position
		# Add enemy position (Maze Hunter)
		self.enemy = (width-1, height-1) # Start enemy at the end
		self.enemy_path = [] # Path for enemy to follow
		self.enemy_thread = None # Thread for enemy movement
		self.maze_update_thread = None # Thread for dynamic maze updates
		self.game_over = False # Flag to indicate game over
		# Creates 2-D array of cells(unique keys)
		# Grid is 2-D, and the unique ids are sequential, i
		# so uses a 2-D to 1-D mapping
		# to get the key since row+col is not unique for all rows and columns
		#	E.g.
		#	width = 5
		#			1-D Mapping	vs    	Naive
		#	grid[2][3] = 	5*2+3 = 13   	vs    	2+3 = 6
		#	grid[3][2] = 	5*3+2 = 17	vs 	3+2 = 6 X Not unique! 
		# use 2D list comprehensions to avoid iterating twice
		self.grid = [[(width*row + col) \
			for row in range(0,height)]\
				for col in range(0, width)]
		# portals[key] = {keys of neighbors}
		self.portals = {}
		# generate the maze by using a kruskals algorithm 
		self.kruskalize()
		# Start enemy and maze update threads
		self.start_enemy_thread()
		self.start_maze_update_thread()	
	

	def __repr__(self):
		'''
		Allows for print(maze)
		@params
			None
		@return
			String : Ascii representation of the Maze
		'''
		return self.to_str()

	def to_str(self):
		''' 
		Defines the string representation of the maze.
		@return
			Maze	: constructed object
		''' 	
		s='' 
		for col in range(0, self.width):
			s+=self.wall_c + self.wall_h
		
		s+=self.wall_c+'\n' 
		# wall if region not the same	
		for row in range(0,self.height):	
			# draw S for start if at (0,0)
			if row == 0:
				s+=self.wall_v + self.start
			else:
				s+=self.wall_v + self.empty	
		
			# draw | if no portal between [row][col] and [row][col-1]	
			for col in range(1, self.width):  
				# if  theres a portal between cell and left cell
				if self.grid[col-1][row] in self.portals[self.grid[col][row]]:
					# if portal remove wall
					c = self.empty
				else:
					# if not portal draw vertical wall
					c = self.wall_v
				# if at [width-1][height-1] draw end marker or cell
				if row == self.height-1 and col == self.width-1:
					c += self.end	
				elif (col, row) == self.enemy:
					c += self.enemy_symbol
				else: # draw cell
					c += self.empty		
				s += c  
			s+=self.wall_v +'\n' 
			# draw - if not portal between [row][col] and [row+1][col]
			for col in range(0, self.width):
				# if edge above (visually below)
				c =self.wall_h
				key = self.grid[col][row]	
				# if not at last row, and theres a portal between cell and above cell
				if row+1 < self.height and self.grid[col][row+1] in self.portals[key]:
						c = self.empty
				s+=self.wall_c + c
			s+=self.wall_c +'\n' 
		s+=self.empty
		return s

	def portals_str(self):
		'''
		Returns a string containing a list of all portal coordinates
		'''
		i = 1
		s = 'Portal Coordinates\n'
		for key, portals in self.portals.items():
			for near in portals.keys():
		                        # print the cell ids
				s += '%-015s' % (str((key, near)))
				# draw 5 portals coordinates per line
				if i % 5 == 0:
					s+='\n'
				i+=1
		return s

	def init_symbols(self, symbols):
		#get symbol colors _color + bg_color
		
		start_color = symbols['start_color'] if 'start_color' in symbols else ''
		start_bg_color = symbols['start_bg_color'] if 'start_bg_color' in symbols else ''

		end_color = symbols['end_color'] if 'end_color' in symbols else ''
		end_bg_color = symbols['end_bg_color'] if 'end_bg_color' in symbols else ''

		wall_color = symbols['wall_color'] if 'wall_color' in symbols else ''
		wall_bg_color=symbols['wall_bg_color'] if 'wall_bg_color' in symbols else''
		
		head_color = symbols['head_color'] if 'head_color' in symbols else ''
		head_bg_color=symbols['head_bg_color'] if 'head_bg_color' in symbols else ''

		tail_color = symbols['tail_color'] if 'tail_color' in symbols else ''
		tail_bg_color = symbols['tail_bg_color'] if 'tail_bg_color' in symbols else ''

		enemy_color = symbols['enemy_color'] if 'enemy_color' in symbols else ''
		enemy_bg_color = symbols['enemy_bg_color'] if 'enemy_bg_color' in symbols else ''

		empty_color = symbols['empty_color'] if 'empty_color' in symbols else ''

		# symbol colors
		self.start = start_bg_color	+ start_color  	+ symbols['start'] 
		self.end =  end_bg_color  	+ end_color  	+ symbols['end']    + empty_color
		self.wall_h = wall_bg_color	+ wall_color  	+ symbols['wall_h'] 
		self.wall_v = wall_bg_color	+ wall_color  	+ symbols['wall_v'] 
		self.wall_c = wall_bg_color	+ wall_color  	+ symbols['wall_c'] 
		self.head = head_bg_color  	+ head_color  	+ symbols['head']   
		self.tail = tail_bg_color  	+ tail_color  	+ symbols['tail']   
		self.enemy_symbol = enemy_bg_color  	+ enemy_color  	+ symbols['enemy']   
		self.empty = empty_color+' '
	
	def kruskalize(self):
		'''
		Kruskal's algorithm, except when grabbing the next available edge, 
		order is randomized. 
		Uses a disjoint set to create a set of keys. 
		Then for each edge seen, the key for each cell is used to determine 
		whether or not the the keys are in the same set.
		If they are not, then the two sets each key belongs to are unioned.
		Each set represents a region on the maze, this finishes until all
		keys are reachable (MST definition) or rather all keys are unioned into 
		single set. 
		@params
			None 
		@return
			None
		'''
		# edge = ((row1, col1), (row2, col2)) such that grid[row][col] = key
		edges_ordered = [ ]
		# First add all neighboring edges into a list
		for row in range(0, self.height):
			for col in range(0, self.width):	
				cell = (col, row)
				left_cell = (col-1, row)
				down_cell = (col, row-1)
				near = []
				# if not a boundary cell, add edge, else ignore
				if col > 0:
					near.append((left_cell, cell))
				if row > 0:
					near.append( (down_cell, cell))
				edges_ordered.extend(near)
				
		# seed the random value
		random.seed(self.seed)
		edges = []
		# shuffle the ordered edges randomly into a new list 
		while len(edges_ordered) > 0:
			# randomly pop an edge
			edges.append(edges_ordered.pop(random.randint(0,len(edges_ordered))-1))
		disjoint_set = ds.DisjointSet()
		for row in range(0, self.height):
			for col  in range(0,self.width):
				# the key is the cells unique id
				key = self.grid[col][row]
				# create the singleton 
				disjoint_set.make_set(key)
				# intialize the keys portal dict
				self.portals[key] = {}
		edge_count = 0
		# eulers formula e = v-1, so the
		# minimum required edges is v for a connected graph!
		# each cell is identified by its key, and each key is a vertex on the MST
		key_count = self.grid[self.width-1][self.height-1] # last key	
		while edge_count < key_count:
			# get next edge ((row1, col1), (row2,col2))
			edge = edges.pop()
			# get the sets for each vertex in the edge
			key_a = self.grid[edge[0][0]][edge[0][1]]
			key_b = self.grid[edge[1][0]][edge[1][1]]
			set_a = disjoint_set.find(key_a)
			set_b = disjoint_set.find(key_b)
			# if they are not in the same set they are not in the 
			# same region in the maze
			if set_a != set_b:
				# add the portal between the cells, 
				# graph is undirected and will search
				# [a][b] or [b][a]
				edge_count+=1	
				self.portals[key_a][key_b] = True 
				self.portals[key_b][key_a] = True 
				disjoint_set.union(set_a, set_b)

	def move(self, direction):
		'''
		Used to indicate of the player has completed the maze
		@params
			direction((int, int)) : Direction to move player
									  
		@return
			None
		'''
		assert(direction in [self.LEFT, self.RIGHT, self.UP, self.DOWN])
		# if new move is the same as last move pop from path onto player 
		new_move = (self.player[0]+direction[0],\
					self.player[1]+direction[1]) 
		valid = False
		# if new move is not within grid
		if new_move[0] < 0 or new_move[0] >= self.width or\
			new_move[1] < 0 or new_move[1] >= self.height:
			return valid
		player_key = self.width*self.player[1] + self.player[0]		
		move_key = self.width*new_move[1] + new_move[0]	
 		#if theres a portal between player and newmove
		if move_key in self.portals[player_key]:
			self.is_moving = True
			#'\033[%d;%dH' % (y x)# move cursor to y, x
			head = '\033[%d;%dH' % (new_move[1]*2+2, new_move[0]*2+2)  + self.head
			# uncolor edge between (edge is between newmove and player)
			edge = '\033[%d;%dH' %  (self.player[1]*2+(new_move[1]-self.player[1])+2,\
									self.player[0]*2+(new_move[0]-self.player[0])+2)
			tail = '\033[%d;%dH' % (self.player[1]*2+2, self.player[0]*2+2) 
			end = '\033[%d;%dH' % ((self.height)*2+2, 0) +self.empty
			# if new move is backtracking to last move then sets player pos to top of path and remove path top
			if len(self.path) > 0 and new_move == self.path[-1]:
				# move cursor to player and color tail, move cursor to player and color empty
				self.player = self.path.pop()
				# move cursor to player and color tail, move cursor to player and color empty
				# uncolor edge between and remove tail
				edge += self.empty
				tail += self.empty
				valid = False # moved back
			# else move progresses path, draws forward and adds move to path
			else:
				self.path.append(self.player)
				self.player = new_move
				#move cursor to position to draw if ANSI
				# color edge between and color tail
				edge += self.tail
				tail += self.tail					
				valid = True # successfully moved forward between portals

			# use write and flush to ensure buffer is emptied completely to avoid flicker
			sys.stdout.write(head+edge+tail+end)
			sys.stdout.flush()
			self.is_moving = False 
		return valid
	


	def solve(self, position=(0,0)):
		''' Uses backtracking to solve maze'''
		if self.is_done():
			return  True
		for direction in [self.LEFT, self.RIGHT, self.UP, self.DOWN]:
				# try a move, move will return false if no portal of backward progress			
				if self.move(direction):
					# after move, set new test position to be current player position
					if self.solve(self.player):
						return True
				# if position changed 
				if position != self.player: 
					# move back from towards previos position
					self.move((position[0]-self.player[0], position[1]-self.player[1]))

		return False


	def heuristic_solve(self, position=(0,0), depth=0, lookahead=10):
		''' Use backtracking with iterative deepening to solve maze with a distance or randomized choice heuristic'''
		if self.is_done():
			return  True
		if depth > 0:
			directions = [self.LEFT, self.RIGHT, self.UP, self.DOWN]
			# sort by distance towards the end dist 0 is closest so ascending order
			#heuristic
			directions.sort(
				#get manhatten distance
				#key=lambda direction: (self.width-self.player[0]+direction[0]-1+self.height-self.player[1]+direction[1]-1)/2.0
				#random
				key=lambda direction: random.random()
				)
			for direction in directions:
					# try a move, move will return false if no portal of backward progress			
					if self.move(direction):
						# after move, set new test position to be current player position
						if self.heuristic_solve(self.player, depth-1,lookahead):
							return True
					# if position changed 
					if position != self.player: 
						# move back from towards previos position
						self.move((position[0]-self.player[0], position[1]-self.player[1]))
			return False
		else:
			return self.heuristic_solve(self.player, lookahead, lookahead+1)



	def start_timer(self):
		self.is_moving = False
		self.timer_thread = threading.Thread(target=self.timer_job)
		self.timer_thread.start() 

	def kill_timer(self):
		self.player = (self.width-1, self.height-1)
		if self.timer_thread != None:
			self.timer_thread.join()

	def end_timer(self):
		self.kill_timer()
		return self.time_taken

	def timer_job(self):
		start_time = time.time()
		# your code
		# prints the current time at the bottom of the maze 
		while not self.is_done():
			# if not currently writing move, print time at bottom
			if not self.is_moving: 
				time_elapsed = time.time() - start_time
				# delay on the update rate (only update every 10th of a second)
				if time_elapsed -self.time_taken > 0.01: 
					self.time_taken = time_elapsed 
					# use write and flush to ensure buffer is emptied completely to avoid flicker
					sys.stdout.write('\033[%d;%dHTime:%.2f' % (self.height*2+2, 0, self.time_taken))
					sys.stdout.flush()
			
		self.time_taken = time.time() - start_time

	def is_done(self):
		''' 
		Used to indicate if the player has completed the maze or game over
		@params
			None 
		@return
			True if player has reached the end or game over
		''' 
		return self.player == (self.width-1, self.height-1) or self.game_over
	
	def get_neighbors(self, position):
		''' 
		Get all valid neighboring cells for a given position
		@params
			position((int, int)) : Current position
		@return
			List of valid neighboring positions
		''' 
		neighbors = []
		current_key = self.width * position[1] + position[0]
		
		for direction in [self.UP, self.DOWN, self.LEFT, self.RIGHT]:
			new_pos = (position[0] + direction[0], position[1] + direction[1])
			# Check if new position is within grid bounds
			if 0 <= new_pos[0] < self.width and 0 <= new_pos[1] < self.height:
				new_key = self.width * new_pos[1] + new_pos[0]
				# Check if there's a portal between current and new position
				if new_key in self.portals[current_key]:
					neighbors.append(new_pos)
		
		return neighbors
	
	def a_star_search(self, start, goal):
		''' 
		A* search algorithm to find the shortest path between start and goal
		@params
			start((int, int)) : Start position
			goal((int, int)) : Goal position
		@return
			List of positions representing the shortest path, or empty list if no path
		''' 
		from heapq import heappop, heappush
		
		# Priority queue for A* search
		open_set = []
		heappush(open_set, (0, start))
		
		# Dictionaries to track came from and cost
		came_from = {}
		cost_so_far = {}
		
		came_from[start] = None
		cost_so_far[start] = 0
		
		while open_set:
			current = heappop(open_set)[1]
			
			if current == goal:
				break
			
			for neighbor in self.get_neighbors(current):
				# Calculate movement cost (1 for each step)
				new_cost = cost_so_far[current] + 1
				# Check if this path is better than any previously found
				if neighbor not in cost_so_far or new_cost < cost_so_far[neighbor]:
					cost_so_far[neighbor] = new_cost
					# Heuristic: Manhattan distance
					heuristic = abs(neighbor[0] - goal[0]) + abs(neighbor[1] - goal[1])
					priority = new_cost + heuristic
					heappush(open_set, (priority, neighbor))
					came_from[neighbor] = current
		
		# Reconstruct the path
		path = []
		current = goal
		while current is not None:
			path.append(current)
			current = came_from.get(current)
		
		# Reverse to get path from start to goal
		path.reverse()
		
		return path if path and path[0] == start else []
	
	def move_enemy(self):
		''' 
		Move the enemy towards the player using A* algorithm
		''' 
		while not self.is_done():
			# Recalculate path every 0.5 seconds
			time.sleep(0.5)
			
			if self.is_moving:
				continue
			
			# Calculate path from enemy to player
			self.enemy_path = self.a_star_search(self.enemy, self.player)
			
			# Move enemy along the path if possible
			if len(self.enemy_path) > 1:
				next_pos = self.enemy_path[1]
				# Calculate direction
				direction = (next_pos[0] - self.enemy[0], next_pos[1] - self.enemy[1])
				
				# Update enemy position
				old_enemy_pos = self.enemy
				self.enemy = next_pos
				
				# Update display
				old_pos = (old_enemy_pos[1] * 2 + 2, old_enemy_pos[0] * 2 + 2)
				new_pos = (self.enemy[1] * 2 + 2, self.enemy[0] * 2 + 2)
				
				# Determine what to draw in the old enemy position
				old_cell_symbol = self.empty
				if old_enemy_pos in self.path:
					old_cell_symbol = self.tail
				if old_enemy_pos == (0, 0):
					old_cell_symbol = self.start
				if old_enemy_pos == (self.width-1, self.height-1):
					old_cell_symbol = self.end
			
				update = f'\033[{old_pos[0]};{old_pos[1]}H{old_cell_symbol}'
				update += f'\033[{new_pos[0]};{new_pos[1]}H{self.enemy_symbol}'
				update += f'\033[{self.height * 2 + 2};0H{self.empty}'
				
				sys.stdout.write(update)
				sys.stdout.flush()
				
				# Check if enemy caught player
				if self.enemy == self.player:
					self.game_over = True
					print(f'\033[{self.height * 2 + 3};0HGame Over! You were caught by the Maze Hunter!')
					sys.stdout.flush()
					break
	
	def start_enemy_thread(self):
		''' 
		Start the enemy movement thread
		''' 
		self.enemy_thread = threading.Thread(target=self.move_enemy)
		self.enemy_thread.daemon = True
		self.enemy_thread.start()
	
	def update_maze(self):
		''' 
		Update the maze dynamically by closing some paths and opening others
		''' 
		while not self.is_done():
			# Update maze every 8 seconds
			time.sleep(8)
			
			if self.is_moving:
				continue
			
			# Calculate number of portals to close (5% of total portals)
			total_portals = sum(len(portals) for portals in self.portals.values()) // 2  # Divide by 2 since portals are bidirectional
			portals_to_close = max(1, int(total_portals * 0.05))
			
			# Get list of all portals
			all_portals = []
			for key, neighbors in self.portals.items():
				for neighbor in neighbors:
					if key < neighbor:  # Only add each portal once
						all_portals.append((key, neighbor))
			
			# Randomly select portals to close
			random.shuffle(all_portals)
			portals_closed = 0
			
			while portals_closed < portals_to_close and all_portals:
				portal = all_portals.pop()
				key1, key2 = portal
				
				# Skip if portal is already closed
				if key2 not in self.portals[key1]:
					continue
				
				# Temporarily close the portal
				del self.portals[key1][key2]
				del self.portals[key2][key1]
				
				# Check if there's still a path from player to exit
				player_to_exit = self.a_star_search(self.player, (self.width-1, self.height-1))
				# Check if there's still a path from enemy to player
				enemy_to_player = self.a_star_search(self.enemy, self.player)
				
				if player_to_exit and enemy_to_player:
					# Keep the portal closed
					portals_closed += 1
				else:
					# Reopen the portal if it disconnects the maze
					self.portals[key1][key2] = True
				self.portals[key2][key1] = True
			
			# Open the same number of new portals
			portals_opened = 0
			max_attempts = portals_to_close * 10  # Prevent infinite loop
			attempts = 0
			
			while portals_opened < portals_to_close and attempts < max_attempts:
				attempts += 1
				# Randomly select two adjacent cells that don't have a portal
				col = random.randint(0, self.width - 1)
				row = random.randint(0, self.height - 1)
				
				# Randomly select a direction
				direction = random.choice([self.UP, self.DOWN, self.LEFT, self.RIGHT])
				new_col = col + direction[0]
				new_row = row + direction[1]
				
				# Check if new position is within grid bounds
				if 0 <= new_col < self.width and 0 <= new_row < self.height:
					key1 = self.grid[col][row]
					key2 = self.grid[new_col][new_row]
					
					# Check if portal already exists
					if key2 not in self.portals[key1]:
						# Open the new portal
						self.portals[key1][key2] = True
						self.portals[key2][key1] = True
						portals_opened += 1
			
			# Redraw the entire maze
			os.system('clear' if os.name != 'nt' else 'cls')
			print(self.to_str())
			print(f'\033[{self.height * 2 + 2};0HTime: {self.time_taken:.2f}')
			sys.stdout.flush()
	
	def start_maze_update_thread(self):
		''' 
		Start the dynamic maze update thread
		''' 
		self.maze_update_thread = threading.Thread(target=self.update_maze)
		self.maze_update_thread.daemon = True
		self.maze_update_thread.start()
	
	def kill_timer(self):
		''' 
		Kill the timer thread and game threads
		''' 
		self.player = (self.width-1, self.height-1)
		if self.timer_thread is not None:
			self.timer_thread.join()
		# The enemy and maze update threads are daemon threads and will exit automatically
	
	def end_timer(self):
		''' 
		End the timer and return the time taken
		''' 
		self.kill_timer()
		return self.time_taken if not self.game_over else -1