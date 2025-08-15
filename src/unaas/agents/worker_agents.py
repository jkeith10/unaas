"""
Specialized Worker Agents for UNAAS.

This module provides various specialized worker agents that handle specific
domains and tasks within the UNAAS system.
"""

import asyncio
import json
import subprocess
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import uuid4

import requests
from bs4 import BeautifulSoup

from .base import BaseAgent, Task, AgentCapability, AgentConfiguration
from ..core.exceptions import TaskExecutionError, TaskValidationError
from ..core.logging import get_logger, performance_monitor
from ..communication.message_bus import MessageBus
from ..memory.manager import MemoryManager


class WebInteractionAgent(BaseAgent):
    """
    Agent specialized in web interactions including browsing, scraping,
    and API communication.
    """
    
    def __init__(
        self,
        agent_id: str = None,
        name: str = "WebInteractionAgent",
        message_bus: Optional[MessageBus] = None,
        memory_manager: Optional[MemoryManager] = None,
        configuration: Optional[AgentConfiguration] = None,
    ):
        capabilities = [
            AgentCapability(
                name="web_browsing",
                description="Browse websites and extract information",
                version="1.0.0"
            ),
            AgentCapability(
                name="api_interaction",
                description="Interact with REST APIs",
                version="1.0.0"
            ),
            AgentCapability(
                name="web_scraping",
                description="Extract structured data from web pages",
                version="1.0.0"
            ),
            AgentCapability(
                name="form_filling",
                description="Fill and submit web forms",
                version="1.0.0"
            ),
        ]
        
        super().__init__(
            agent_id=agent_id or f"web-agent-{uuid4()}",
            name=name,
            agent_type="web_interaction",
            capabilities=capabilities,
            configuration=configuration,
            message_bus=message_bus,
            memory_manager=memory_manager,
        )
    
    async def validate_task(self, task: Task) -> bool:
        """Validate web interaction tasks."""
        valid_task_types = [
            "browse_url",
            "scrape_data",
            "api_request",
            "search_web",
            "download_file",
        ]
        
        if task.type not in valid_task_types:
            raise TaskValidationError(f"Invalid task type for web agent: {task.type}")
        
        if task.type == "browse_url" and "url" not in task.input_data:
            raise TaskValidationError("browse_url task requires 'url' in input_data")
        
        if task.type == "api_request" and "endpoint" not in task.input_data:
            raise TaskValidationError("api_request task requires 'endpoint' in input_data")
        
        return True
    
    @performance_monitor("web_task_execution")
    async def execute_task(self, task: Task) -> Dict[str, Any]:
        """Execute web interaction tasks."""
        if task.type == "browse_url":
            return await self._browse_url(task)
        elif task.type == "scrape_data":
            return await self._scrape_data(task)
        elif task.type == "api_request":
            return await self._api_request(task)
        elif task.type == "search_web":
            return await self._search_web(task)
        elif task.type == "download_file":
            return await self._download_file(task)
        else:
            raise TaskExecutionError(f"Unknown web task type: {task.type}")
    
    async def _browse_url(self, task: Task) -> Dict[str, Any]:
        """Browse a URL and extract basic information."""
        url = task.input_data["url"]
        
        try:
            response = requests.get(url, timeout=30)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Extract basic information
            title = soup.find('title')
            title_text = title.get_text().strip() if title else "No title"
            
            # Extract meta description
            meta_desc = soup.find('meta', attrs={'name': 'description'})
            description = meta_desc.get('content', '') if meta_desc else ''
            
            # Extract headings
            headings = []
            for h in soup.find_all(['h1', 'h2', 'h3']):
                headings.append({
                    'level': h.name,
                    'text': h.get_text().strip()
                })
            
            # Extract links
            links = []
            for link in soup.find_all('a', href=True)[:10]:  # Limit to first 10 links
                links.append({
                    'text': link.get_text().strip(),
                    'href': link['href']
                })
            
            return {
                "url": url,
                "title": title_text,
                "description": description,
                "headings": headings,
                "links": links,
                "status_code": response.status_code,
                "content_length": len(response.content),
                "timestamp": datetime.utcnow().isoformat()
            }
        
        except Exception as e:
            raise TaskExecutionError(f"Failed to browse URL {url}: {str(e)}")
    
    async def _scrape_data(self, task: Task) -> Dict[str, Any]:
        """Scrape structured data from a web page."""
        url = task.input_data["url"]
        selectors = task.input_data.get("selectors", {})
        
        try:
            response = requests.get(url, timeout=30)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            scraped_data = {}
            
            for field_name, selector in selectors.items():
                elements = soup.select(selector)
                if elements:
                    if len(elements) == 1:
                        scraped_data[field_name] = elements[0].get_text().strip()
                    else:
                        scraped_data[field_name] = [el.get_text().strip() for el in elements]
                else:
                    scraped_data[field_name] = None
            
            return {
                "url": url,
                "scraped_data": scraped_data,
                "elements_found": len(scraped_data),
                "timestamp": datetime.utcnow().isoformat()
            }
        
        except Exception as e:
            raise TaskExecutionError(f"Failed to scrape data from {url}: {str(e)}")
    
    async def _api_request(self, task: Task) -> Dict[str, Any]:
        """Make an API request."""
        endpoint = task.input_data["endpoint"]
        method = task.input_data.get("method", "GET").upper()
        headers = task.input_data.get("headers", {})
        params = task.input_data.get("params", {})
        data = task.input_data.get("data", {})
        
        try:
            if method == "GET":
                response = requests.get(endpoint, headers=headers, params=params, timeout=30)
            elif method == "POST":
                response = requests.post(endpoint, headers=headers, params=params, json=data, timeout=30)
            elif method == "PUT":
                response = requests.put(endpoint, headers=headers, params=params, json=data, timeout=30)
            elif method == "DELETE":
                response = requests.delete(endpoint, headers=headers, params=params, timeout=30)
            else:
                raise TaskExecutionError(f"Unsupported HTTP method: {method}")
            
            # Try to parse JSON response
            try:
                response_data = response.json()
            except:
                response_data = response.text
            
            return {
                "endpoint": endpoint,
                "method": method,
                "status_code": response.status_code,
                "response_data": response_data,
                "response_headers": dict(response.headers),
                "timestamp": datetime.utcnow().isoformat()
            }
        
        except Exception as e:
            raise TaskExecutionError(f"API request failed for {endpoint}: {str(e)}")
    
    async def _search_web(self, task: Task) -> Dict[str, Any]:
        """Search the web for information."""
        query = task.input_data["query"]
        max_results = task.input_data.get("max_results", 10)
        
        # This is a simplified implementation - in a real system,
        # you would use a proper search API like Google Custom Search
        
        try:
            # Use DuckDuckGo as a simple search example
            search_url = f"https://duckduckgo.com/html/?q={query}"
            response = requests.get(search_url, timeout=30)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            results = []
            for result in soup.find_all('div', class_='result')[:max_results]:
                title_elem = result.find('a', class_='result__a')
                snippet_elem = result.find('a', class_='result__snippet')
                
                if title_elem:
                    results.append({
                        'title': title_elem.get_text().strip(),
                        'url': title_elem.get('href', ''),
                        'snippet': snippet_elem.get_text().strip() if snippet_elem else ''
                    })
            
            return {
                "query": query,
                "results": results,
                "total_results": len(results),
                "timestamp": datetime.utcnow().isoformat()
            }
        
        except Exception as e:
            raise TaskExecutionError(f"Web search failed for query '{query}': {str(e)}")
    
    async def _download_file(self, task: Task) -> Dict[str, Any]:
        """Download a file from a URL."""
        url = task.input_data["url"]
        filename = task.input_data.get("filename")
        
        try:
            response = requests.get(url, timeout=60, stream=True)
            response.raise_for_status()
            
            if not filename:
                # Try to extract filename from URL or Content-Disposition header
                if 'content-disposition' in response.headers:
                    filename = response.headers['content-disposition'].split('filename=')[-1].strip('"')
                else:
                    filename = url.split('/')[-1] or 'downloaded_file'
            
            # Save file to data directory
            file_path = f"/home/ubuntu/unaas/data/{filename}"
            
            with open(file_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            return {
                "url": url,
                "filename": filename,
                "file_path": file_path,
                "file_size": len(response.content),
                "content_type": response.headers.get('content-type', ''),
                "timestamp": datetime.utcnow().isoformat()
            }
        
        except Exception as e:
            raise TaskExecutionError(f"File download failed for {url}: {str(e)}")


class CodeExecutionAgent(BaseAgent):
    """
    Agent specialized in code execution and development tasks.
    """
    
    def __init__(
        self,
        agent_id: str = None,
        name: str = "CodeExecutionAgent",
        message_bus: Optional[MessageBus] = None,
        memory_manager: Optional[MemoryManager] = None,
        configuration: Optional[AgentConfiguration] = None,
    ):
        capabilities = [
            AgentCapability(
                name="python_execution",
                description="Execute Python code safely",
                version="1.0.0"
            ),
            AgentCapability(
                name="shell_execution",
                description="Execute shell commands",
                version="1.0.0"
            ),
            AgentCapability(
                name="code_analysis",
                description="Analyze and validate code",
                version="1.0.0"
            ),
            AgentCapability(
                name="file_operations",
                description="Read, write, and manipulate files",
                version="1.0.0"
            ),
        ]
        
        super().__init__(
            agent_id=agent_id or f"code-agent-{uuid4()}",
            name=name,
            agent_type="code_execution",
            capabilities=capabilities,
            configuration=configuration,
            message_bus=message_bus,
            memory_manager=memory_manager,
        )
    
    async def validate_task(self, task: Task) -> bool:
        """Validate code execution tasks."""
        valid_task_types = [
            "execute_python",
            "execute_shell",
            "analyze_code",
            "read_file",
            "write_file",
            "create_script",
        ]
        
        if task.type not in valid_task_types:
            raise TaskValidationError(f"Invalid task type for code agent: {task.type}")
        
        if task.type in ["execute_python", "execute_shell"] and "code" not in task.input_data:
            raise TaskValidationError(f"{task.type} task requires 'code' in input_data")
        
        if task.type in ["read_file", "write_file"] and "file_path" not in task.input_data:
            raise TaskValidationError(f"{task.type} task requires 'file_path' in input_data")
        
        return True
    
    @performance_monitor("code_task_execution")
    async def execute_task(self, task: Task) -> Dict[str, Any]:
        """Execute code-related tasks."""
        if task.type == "execute_python":
            return await self._execute_python(task)
        elif task.type == "execute_shell":
            return await self._execute_shell(task)
        elif task.type == "analyze_code":
            return await self._analyze_code(task)
        elif task.type == "read_file":
            return await self._read_file(task)
        elif task.type == "write_file":
            return await self._write_file(task)
        elif task.type == "create_script":
            return await self._create_script(task)
        else:
            raise TaskExecutionError(f"Unknown code task type: {task.type}")
    
    async def _execute_python(self, task: Task) -> Dict[str, Any]:
        """Execute Python code safely."""
        code = task.input_data["code"]
        timeout = task.input_data.get("timeout", 30)
        
        try:
            # Create a temporary Python file
            script_path = f"/tmp/unaas_script_{uuid4()}.py"
            
            with open(script_path, 'w') as f:
                f.write(code)
            
            # Execute the script
            result = subprocess.run(
                ["python3", script_path],
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd="/home/ubuntu/unaas"
            )
            
            # Clean up
            try:
                import os
                os.remove(script_path)
            except:
                pass
            
            return {
                "code": code,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "return_code": result.returncode,
                "execution_time": timeout,
                "timestamp": datetime.utcnow().isoformat()
            }
        
        except subprocess.TimeoutExpired:
            raise TaskExecutionError(f"Python code execution timed out after {timeout} seconds")
        except Exception as e:
            raise TaskExecutionError(f"Python code execution failed: {str(e)}")
    
    async def _execute_shell(self, task: Task) -> Dict[str, Any]:
        """Execute shell commands."""
        command = task.input_data["code"]  # Using 'code' field for consistency
        timeout = task.input_data.get("timeout", 30)
        working_dir = task.input_data.get("working_dir", "/home/ubuntu/unaas")
        
        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=working_dir
            )
            
            return {
                "command": command,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "return_code": result.returncode,
                "working_dir": working_dir,
                "execution_time": timeout,
                "timestamp": datetime.utcnow().isoformat()
            }
        
        except subprocess.TimeoutExpired:
            raise TaskExecutionError(f"Shell command timed out after {timeout} seconds")
        except Exception as e:
            raise TaskExecutionError(f"Shell command execution failed: {str(e)}")
    
    async def _analyze_code(self, task: Task) -> Dict[str, Any]:
        """Analyze code for syntax and basic quality metrics."""
        code = task.input_data["code"]
        language = task.input_data.get("language", "python")
        
        try:
            analysis_result = {
                "language": language,
                "line_count": len(code.split('\n')),
                "character_count": len(code),
                "syntax_valid": True,
                "issues": [],
                "suggestions": []
            }
            
            if language.lower() == "python":
                # Basic Python syntax check
                try:
                    compile(code, '<string>', 'exec')
                except SyntaxError as e:
                    analysis_result["syntax_valid"] = False
                    analysis_result["issues"].append(f"Syntax error: {str(e)}")
                
                # Basic code quality checks
                if "import os" in code and "os.system" in code:
                    analysis_result["issues"].append("Potentially unsafe os.system() usage detected")
                
                if len(code.split('\n')) > 100:
                    analysis_result["suggestions"].append("Consider breaking large code into smaller functions")
            
            return analysis_result
        
        except Exception as e:
            raise TaskExecutionError(f"Code analysis failed: {str(e)}")
    
    async def _read_file(self, task: Task) -> Dict[str, Any]:
        """Read file contents."""
        file_path = task.input_data["file_path"]
        encoding = task.input_data.get("encoding", "utf-8")
        max_size = task.input_data.get("max_size", 1024 * 1024)  # 1MB default
        
        try:
            import os
            
            if not os.path.exists(file_path):
                raise TaskExecutionError(f"File not found: {file_path}")
            
            file_size = os.path.getsize(file_path)
            if file_size > max_size:
                raise TaskExecutionError(f"File too large: {file_size} bytes (max: {max_size})")
            
            with open(file_path, 'r', encoding=encoding) as f:
                content = f.read()
            
            return {
                "file_path": file_path,
                "content": content,
                "file_size": file_size,
                "encoding": encoding,
                "line_count": len(content.split('\n')),
                "timestamp": datetime.utcnow().isoformat()
            }
        
        except Exception as e:
            raise TaskExecutionError(f"Failed to read file {file_path}: {str(e)}")
    
    async def _write_file(self, task: Task) -> Dict[str, Any]:
        """Write content to file."""
        file_path = task.input_data["file_path"]
        content = task.input_data["content"]
        encoding = task.input_data.get("encoding", "utf-8")
        mode = task.input_data.get("mode", "w")  # 'w' for write, 'a' for append
        
        try:
            import os
            
            # Create directory if it doesn't exist
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            
            with open(file_path, mode, encoding=encoding) as f:
                f.write(content)
            
            file_size = os.path.getsize(file_path)
            
            return {
                "file_path": file_path,
                "content_length": len(content),
                "file_size": file_size,
                "encoding": encoding,
                "mode": mode,
                "timestamp": datetime.utcnow().isoformat()
            }
        
        except Exception as e:
            raise TaskExecutionError(f"Failed to write file {file_path}: {str(e)}")
    
    async def _create_script(self, task: Task) -> Dict[str, Any]:
        """Create an executable script file."""
        script_name = task.input_data["script_name"]
        script_content = task.input_data["script_content"]
        script_type = task.input_data.get("script_type", "python")
        make_executable = task.input_data.get("make_executable", True)
        
        try:
            import os
            import stat
            
            # Determine file extension and shebang
            if script_type.lower() == "python":
                file_extension = ".py"
                shebang = "#!/usr/bin/env python3\n"
            elif script_type.lower() == "bash":
                file_extension = ".sh"
                shebang = "#!/bin/bash\n"
            else:
                file_extension = ""
                shebang = ""
            
            # Create script file path
            script_path = f"/home/ubuntu/unaas/scripts/{script_name}{file_extension}"
            
            # Prepare script content with shebang
            full_content = shebang + script_content if shebang else script_content
            
            # Write script file
            os.makedirs(os.path.dirname(script_path), exist_ok=True)
            with open(script_path, 'w') as f:
                f.write(full_content)
            
            # Make executable if requested
            if make_executable:
                current_permissions = os.stat(script_path).st_mode
                os.chmod(script_path, current_permissions | stat.S_IEXEC)
            
            return {
                "script_name": script_name,
                "script_path": script_path,
                "script_type": script_type,
                "content_length": len(full_content),
                "executable": make_executable,
                "timestamp": datetime.utcnow().isoformat()
            }
        
        except Exception as e:
            raise TaskExecutionError(f"Failed to create script {script_name}: {str(e)}")


class DataProcessingAgent(BaseAgent):
    """
    Agent specialized in data processing, analysis, and transformation.
    """
    
    def __init__(
        self,
        agent_id: str = None,
        name: str = "DataProcessingAgent",
        message_bus: Optional[MessageBus] = None,
        memory_manager: Optional[MemoryManager] = None,
        configuration: Optional[AgentConfiguration] = None,
    ):
        capabilities = [
            AgentCapability(
                name="data_analysis",
                description="Analyze and process structured data",
                version="1.0.0"
            ),
            AgentCapability(
                name="data_transformation",
                description="Transform data between formats",
                version="1.0.0"
            ),
            AgentCapability(
                name="statistical_analysis",
                description="Perform statistical analysis on datasets",
                version="1.0.0"
            ),
            AgentCapability(
                name="data_visualization",
                description="Create charts and visualizations",
                version="1.0.0"
            ),
        ]
        
        super().__init__(
            agent_id=agent_id or f"data-agent-{uuid4()}",
            name=name,
            agent_type="data_processing",
            capabilities=capabilities,
            configuration=configuration,
            message_bus=message_bus,
            memory_manager=memory_manager,
        )
    
    async def validate_task(self, task: Task) -> bool:
        """Validate data processing tasks."""
        valid_task_types = [
            "analyze_data",
            "transform_data",
            "calculate_statistics",
            "create_visualization",
            "process_csv",
            "process_json",
        ]
        
        if task.type not in valid_task_types:
            raise TaskValidationError(f"Invalid task type for data agent: {task.type}")
        
        if task.type in ["analyze_data", "transform_data"] and "data" not in task.input_data:
            raise TaskValidationError(f"{task.type} task requires 'data' in input_data")
        
        return True
    
    @performance_monitor("data_task_execution")
    async def execute_task(self, task: Task) -> Dict[str, Any]:
        """Execute data processing tasks."""
        if task.type == "analyze_data":
            return await self._analyze_data(task)
        elif task.type == "transform_data":
            return await self._transform_data(task)
        elif task.type == "calculate_statistics":
            return await self._calculate_statistics(task)
        elif task.type == "create_visualization":
            return await self._create_visualization(task)
        elif task.type == "process_csv":
            return await self._process_csv(task)
        elif task.type == "process_json":
            return await self._process_json(task)
        else:
            raise TaskExecutionError(f"Unknown data task type: {task.type}")
    
    async def _analyze_data(self, task: Task) -> Dict[str, Any]:
        """Analyze structured data."""
        data = task.input_data["data"]
        analysis_type = task.input_data.get("analysis_type", "basic")
        
        try:
            if isinstance(data, list) and data:
                # Analyze list of items
                total_items = len(data)
                
                # Basic statistics for numeric data
                numeric_data = [item for item in data if isinstance(item, (int, float))]
                
                analysis_result = {
                    "total_items": total_items,
                    "data_types": list(set(type(item).__name__ for item in data)),
                    "sample_data": data[:5],  # First 5 items as sample
                }
                
                if numeric_data:
                    analysis_result["numeric_analysis"] = {
                        "count": len(numeric_data),
                        "min": min(numeric_data),
                        "max": max(numeric_data),
                        "average": sum(numeric_data) / len(numeric_data),
                        "sum": sum(numeric_data)
                    }
                
                # Analyze string data
                string_data = [item for item in data if isinstance(item, str)]
                if string_data:
                    analysis_result["string_analysis"] = {
                        "count": len(string_data),
                        "average_length": sum(len(s) for s in string_data) / len(string_data),
                        "unique_values": len(set(string_data))
                    }
            
            elif isinstance(data, dict):
                # Analyze dictionary data
                analysis_result = {
                    "total_keys": len(data),
                    "keys": list(data.keys()),
                    "value_types": list(set(type(v).__name__ for v in data.values())),
                    "sample_data": dict(list(data.items())[:5])
                }
            
            else:
                analysis_result = {
                    "data_type": type(data).__name__,
                    "data_value": str(data)[:100]  # First 100 characters
                }
            
            analysis_result["analysis_type"] = analysis_type
            analysis_result["timestamp"] = datetime.utcnow().isoformat()
            
            return analysis_result
        
        except Exception as e:
            raise TaskExecutionError(f"Data analysis failed: {str(e)}")
    
    async def _transform_data(self, task: Task) -> Dict[str, Any]:
        """Transform data between formats."""
        data = task.input_data["data"]
        target_format = task.input_data.get("target_format", "json")
        transformation_rules = task.input_data.get("transformation_rules", {})
        
        try:
            transformed_data = data
            
            # Apply transformation rules
            if transformation_rules:
                if isinstance(data, list):
                    transformed_data = []
                    for item in data:
                        if isinstance(item, dict):
                            transformed_item = {}
                            for key, value in item.items():
                                new_key = transformation_rules.get(key, key)
                                transformed_item[new_key] = value
                            transformed_data.append(transformed_item)
                        else:
                            transformed_data.append(item)
                
                elif isinstance(data, dict):
                    transformed_data = {}
                    for key, value in data.items():
                        new_key = transformation_rules.get(key, key)
                        transformed_data[new_key] = value
            
            # Format conversion
            if target_format.lower() == "json":
                formatted_data = json.dumps(transformed_data, indent=2, default=str)
            elif target_format.lower() == "csv":
                # Simple CSV conversion for list of dicts
                if isinstance(transformed_data, list) and transformed_data and isinstance(transformed_data[0], dict):
                    import csv
                    import io
                    
                    output = io.StringIO()
                    writer = csv.DictWriter(output, fieldnames=transformed_data[0].keys())
                    writer.writeheader()
                    writer.writerows(transformed_data)
                    formatted_data = output.getvalue()
                else:
                    formatted_data = str(transformed_data)
            else:
                formatted_data = str(transformed_data)
            
            return {
                "original_data": data,
                "transformed_data": transformed_data,
                "formatted_data": formatted_data,
                "target_format": target_format,
                "transformation_rules": transformation_rules,
                "timestamp": datetime.utcnow().isoformat()
            }
        
        except Exception as e:
            raise TaskExecutionError(f"Data transformation failed: {str(e)}")
    
    async def _calculate_statistics(self, task: Task) -> Dict[str, Any]:
        """Calculate statistical measures for numeric data."""
        data = task.input_data["data"]
        
        try:
            # Extract numeric values
            if isinstance(data, list):
                numeric_data = [item for item in data if isinstance(item, (int, float))]
            elif isinstance(data, dict):
                numeric_data = [value for value in data.values() if isinstance(value, (int, float))]
            else:
                numeric_data = [data] if isinstance(data, (int, float)) else []
            
            if not numeric_data:
                raise TaskExecutionError("No numeric data found for statistical analysis")
            
            # Calculate statistics
            n = len(numeric_data)
            mean = sum(numeric_data) / n
            sorted_data = sorted(numeric_data)
            
            # Median
            if n % 2 == 0:
                median = (sorted_data[n//2 - 1] + sorted_data[n//2]) / 2
            else:
                median = sorted_data[n//2]
            
            # Variance and standard deviation
            variance = sum((x - mean) ** 2 for x in numeric_data) / n
            std_dev = variance ** 0.5
            
            statistics = {
                "count": n,
                "min": min(numeric_data),
                "max": max(numeric_data),
                "sum": sum(numeric_data),
                "mean": mean,
                "median": median,
                "variance": variance,
                "standard_deviation": std_dev,
                "range": max(numeric_data) - min(numeric_data),
                "timestamp": datetime.utcnow().isoformat()
            }
            
            return statistics
        
        except Exception as e:
            raise TaskExecutionError(f"Statistical calculation failed: {str(e)}")
    
    async def _create_visualization(self, task: Task) -> Dict[str, Any]:
        """Create a simple data visualization."""
        data = task.input_data["data"]
        chart_type = task.input_data.get("chart_type", "bar")
        
        try:
            # This is a simplified visualization - in a real implementation,
            # you would use libraries like matplotlib or plotly
            
            if isinstance(data, dict):
                labels = list(data.keys())
                values = list(data.values())
            elif isinstance(data, list) and data and isinstance(data[0], dict):
                # Assume first key is label, second is value
                keys = list(data[0].keys())
                if len(keys) >= 2:
                    labels = [item[keys[0]] for item in data]
                    values = [item[keys[1]] for item in data]
                else:
                    labels = [f"Item {i}" for i in range(len(data))]
                    values = [item[keys[0]] if keys else 0 for item in data]
            else:
                labels = [f"Item {i}" for i in range(len(data))]
                values = data if isinstance(data, list) else [data]
            
            # Create simple ASCII chart for demonstration
            if chart_type == "bar" and values:
                max_value = max(values) if values else 1
                chart_lines = []
                
                for i, (label, value) in enumerate(zip(labels[:10], values[:10])):  # Limit to 10 items
                    bar_length = int((value / max_value) * 20) if max_value > 0 else 0
                    bar = "█" * bar_length
                    chart_lines.append(f"{label[:15]:15} | {bar} {value}")
                
                ascii_chart = "\n".join(chart_lines)
            else:
                ascii_chart = "Chart type not supported for ASCII rendering"
            
            return {
                "chart_type": chart_type,
                "data_points": len(values),
                "labels": labels[:10],  # First 10 labels
                "values": values[:10],  # First 10 values
                "ascii_chart": ascii_chart,
                "timestamp": datetime.utcnow().isoformat()
            }
        
        except Exception as e:
            raise TaskExecutionError(f"Visualization creation failed: {str(e)}")
    
    async def _process_csv(self, task: Task) -> Dict[str, Any]:
        """Process CSV data."""
        csv_data = task.input_data.get("csv_data")
        file_path = task.input_data.get("file_path")
        operation = task.input_data.get("operation", "parse")
        
        try:
            import csv
            import io
            
            if file_path:
                with open(file_path, 'r') as f:
                    csv_content = f.read()
            else:
                csv_content = csv_data
            
            if not csv_content:
                raise TaskExecutionError("No CSV data provided")
            
            # Parse CSV
            csv_reader = csv.DictReader(io.StringIO(csv_content))
            rows = list(csv_reader)
            
            result = {
                "operation": operation,
                "total_rows": len(rows),
                "columns": csv_reader.fieldnames,
                "sample_rows": rows[:5],  # First 5 rows
                "timestamp": datetime.utcnow().isoformat()
            }
            
            if operation == "analyze":
                # Add analysis
                result["analysis"] = await self._analyze_data({"data": rows})
            
            return result
        
        except Exception as e:
            raise TaskExecutionError(f"CSV processing failed: {str(e)}")
    
    async def _process_json(self, task: Task) -> Dict[str, Any]:
        """Process JSON data."""
        json_data = task.input_data.get("json_data")
        file_path = task.input_data.get("file_path")
        operation = task.input_data.get("operation", "parse")
        
        try:
            if file_path:
                with open(file_path, 'r') as f:
                    json_content = f.read()
            else:
                json_content = json_data
            
            if not json_content:
                raise TaskExecutionError("No JSON data provided")
            
            # Parse JSON
            parsed_data = json.loads(json_content)
            
            result = {
                "operation": operation,
                "data_type": type(parsed_data).__name__,
                "parsed_data": parsed_data,
                "timestamp": datetime.utcnow().isoformat()
            }
            
            if operation == "analyze":
                # Add analysis
                result["analysis"] = await self._analyze_data({"data": parsed_data})
            
            return result
        
        except Exception as e:
            raise TaskExecutionError(f"JSON processing failed: {str(e)}")


class GeneralWorkerAgent(BaseAgent):
    """
    General-purpose worker agent that can handle various basic tasks.
    """
    
    def __init__(
        self,
        agent_id: str = None,
        name: str = "GeneralWorkerAgent",
        message_bus: Optional[MessageBus] = None,
        memory_manager: Optional[MemoryManager] = None,
        configuration: Optional[AgentConfiguration] = None,
    ):
        capabilities = [
            AgentCapability(
                name="general_processing",
                description="Handle general-purpose tasks",
                version="1.0.0"
            ),
            AgentCapability(
                name="text_processing",
                description="Process and manipulate text",
                version="1.0.0"
            ),
            AgentCapability(
                name="basic_calculations",
                description="Perform basic mathematical calculations",
                version="1.0.0"
            ),
            AgentCapability(
                name="format_conversion",
                description="Convert between different data formats",
                version="1.0.0"
            ),
        ]
        
        super().__init__(
            agent_id=agent_id or f"general-agent-{uuid4()}",
            name=name,
            agent_type="general_worker",
            capabilities=capabilities,
            configuration=configuration,
            message_bus=message_bus,
            memory_manager=memory_manager,
        )
    
    async def validate_task(self, task: Task) -> bool:
        """Validate general worker tasks."""
        # General worker can handle most task types
        return True
    
    @performance_monitor("general_task_execution")
    async def execute_task(self, task: Task) -> Dict[str, Any]:
        """Execute general tasks."""
        if task.type == "process_text":
            return await self._process_text(task)
        elif task.type == "calculate":
            return await self._calculate(task)
        elif task.type == "convert_format":
            return await self._convert_format(task)
        elif task.type == "process_general_request":
            return await self._process_general_request(task)
        else:
            # Default handling for unknown task types
            return await self._handle_unknown_task(task)
    
    async def _process_text(self, task: Task) -> Dict[str, Any]:
        """Process text data."""
        text = task.input_data.get("text", "")
        operation = task.input_data.get("operation", "analyze")
        
        try:
            result = {
                "original_text": text,
                "operation": operation,
                "timestamp": datetime.utcnow().isoformat()
            }
            
            if operation == "analyze":
                result.update({
                    "character_count": len(text),
                    "word_count": len(text.split()),
                    "line_count": len(text.split('\n')),
                    "paragraph_count": len([p for p in text.split('\n\n') if p.strip()])
                })
            
            elif operation == "uppercase":
                result["processed_text"] = text.upper()
            
            elif operation == "lowercase":
                result["processed_text"] = text.lower()
            
            elif operation == "reverse":
                result["processed_text"] = text[::-1]
            
            elif operation == "word_frequency":
                words = text.lower().split()
                word_freq = {}
                for word in words:
                    word_freq[word] = word_freq.get(word, 0) + 1
                result["word_frequency"] = dict(sorted(word_freq.items(), key=lambda x: x[1], reverse=True)[:10])
            
            else:
                result["processed_text"] = text
                result["note"] = f"Unknown operation '{operation}', returning original text"
            
            return result
        
        except Exception as e:
            raise TaskExecutionError(f"Text processing failed: {str(e)}")
    
    async def _calculate(self, task: Task) -> Dict[str, Any]:
        """Perform basic calculations."""
        expression = task.input_data.get("expression", "")
        numbers = task.input_data.get("numbers", [])
        operation = task.input_data.get("operation", "sum")
        
        try:
            result = {
                "operation": operation,
                "timestamp": datetime.utcnow().isoformat()
            }
            
            if expression:
                # Evaluate mathematical expression (safely)
                try:
                    # Only allow basic mathematical operations
                    allowed_chars = set("0123456789+-*/.() ")
                    if all(c in allowed_chars for c in expression):
                        calc_result = eval(expression)
                        result.update({
                            "expression": expression,
                            "result": calc_result
                        })
                    else:
                        raise ValueError("Expression contains invalid characters")
                except:
                    result.update({
                        "expression": expression,
                        "error": "Invalid expression"
                    })
            
            elif numbers:
                # Perform operation on list of numbers
                numeric_values = [n for n in numbers if isinstance(n, (int, float))]
                
                if not numeric_values:
                    raise TaskExecutionError("No valid numbers provided")
                
                if operation == "sum":
                    calc_result = sum(numeric_values)
                elif operation == "average":
                    calc_result = sum(numeric_values) / len(numeric_values)
                elif operation == "min":
                    calc_result = min(numeric_values)
                elif operation == "max":
                    calc_result = max(numeric_values)
                elif operation == "product":
                    calc_result = 1
                    for n in numeric_values:
                        calc_result *= n
                else:
                    calc_result = sum(numeric_values)  # Default to sum
                
                result.update({
                    "numbers": numeric_values,
                    "result": calc_result
                })
            
            else:
                raise TaskExecutionError("No expression or numbers provided for calculation")
            
            return result
        
        except Exception as e:
            raise TaskExecutionError(f"Calculation failed: {str(e)}")
    
    async def _convert_format(self, task: Task) -> Dict[str, Any]:
        """Convert data between formats."""
        data = task.input_data.get("data")
        source_format = task.input_data.get("source_format", "auto")
        target_format = task.input_data.get("target_format", "json")
        
        try:
            # Auto-detect source format if needed
            if source_format == "auto":
                if isinstance(data, dict):
                    source_format = "dict"
                elif isinstance(data, list):
                    source_format = "list"
                elif isinstance(data, str):
                    try:
                        json.loads(data)
                        source_format = "json"
                    except:
                        source_format = "text"
                else:
                    source_format = "unknown"
            
            # Convert to target format
            if target_format == "json":
                if isinstance(data, str):
                    try:
                        parsed_data = json.loads(data)
                        converted_data = json.dumps(parsed_data, indent=2)
                    except:
                        converted_data = json.dumps(data, indent=2)
                else:
                    converted_data = json.dumps(data, indent=2, default=str)
            
            elif target_format == "text":
                converted_data = str(data)
            
            elif target_format == "list":
                if isinstance(data, str):
                    converted_data = data.split('\n')
                elif isinstance(data, dict):
                    converted_data = list(data.values())
                else:
                    converted_data = [data]
            
            else:
                converted_data = data
            
            return {
                "original_data": data,
                "source_format": source_format,
                "target_format": target_format,
                "converted_data": converted_data,
                "timestamp": datetime.utcnow().isoformat()
            }
        
        except Exception as e:
            raise TaskExecutionError(f"Format conversion failed: {str(e)}")
    
    async def _process_general_request(self, task: Task) -> Dict[str, Any]:
        """Process a general request."""
        request = task.input_data.get("request", "")
        context = task.input_data.get("context", {})
        
        try:
            # This is a simplified general request processor
            # In a real implementation, this would use NLP to understand the request
            
            result = {
                "request": request,
                "context": context,
                "processed": True,
                "response": f"Processed general request: {request}",
                "timestamp": datetime.utcnow().isoformat()
            }
            
            # Simple keyword-based processing
            request_lower = request.lower()
            
            if "hello" in request_lower or "hi" in request_lower:
                result["response"] = "Hello! How can I help you?"
            elif "time" in request_lower:
                result["response"] = f"Current time: {datetime.utcnow().isoformat()}"
            elif "help" in request_lower:
                result["response"] = "I'm a general worker agent. I can help with text processing, calculations, and format conversions."
            elif "status" in request_lower:
                result["response"] = "System is operational and ready to process tasks."
            else:
                result["response"] = f"I've received your request: '{request}'. This is a general acknowledgment."
            
            return result
        
        except Exception as e:
            raise TaskExecutionError(f"General request processing failed: {str(e)}")
    
    async def _handle_unknown_task(self, task: Task) -> Dict[str, Any]:
        """Handle unknown task types."""
        return {
            "task_type": task.type,
            "input_data": task.input_data,
            "status": "acknowledged",
            "message": f"Unknown task type '{task.type}' handled by general worker",
            "timestamp": datetime.utcnow().isoformat()
        }

