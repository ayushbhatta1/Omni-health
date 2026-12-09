import React from 'react';
import {
  Box,
  VStack,
  Heading,
  Text,
  List,
  ListItem,
  ListIcon,
  Alert,
  AlertIcon,
  AlertTitle,
  AlertDescription,
} from '@chakra-ui/react';
import { FaCheckCircle, FaExclamationTriangle } from 'react-icons/fa';
import type { AnalysisResult as AnalysisResultType } from '../types';

interface AnalysisResultProps {
  // Only the fields the card shows, so the API response can be passed directly
  result: Pick<AnalysisResultType, 'findings' | 'recommendations' | 'confidence' | 'disclaimer'> & {
    urgent?: boolean;
    urgent_message?: string | null;
  };
}

export const AnalysisResult: React.FC<AnalysisResultProps> = ({ result }) => {
  if (result.urgent) {
    return (
      <VStack spacing={4} align="stretch" w="100%">
        <Alert status="error" variant="solid" role="alert" alignItems="flex-start">
          <AlertIcon />
          <Box>
            <AlertTitle fontSize="lg">Get urgent help now</AlertTitle>
            <AlertDescription fontSize="md">{result.urgent_message}</AlertDescription>
          </Box>
        </Alert>
        <Text fontSize="md">{result.disclaimer}</Text>
      </VStack>
    );
  }
  return (
    <VStack spacing={4} align="stretch" w="100%">
      <Alert status="warning" variant="left-accent" alignItems="flex-start">
        <AlertIcon />
        <Box>
          <AlertTitle>Not a diagnosis</AlertTitle>
          <AlertDescription fontSize="md">{result.disclaimer}</AlertDescription>
        </Box>
      </Alert>
      <Box>
        <Heading size="md" mb={2}>
          Analysis Results
        </Heading>
      </Box>

      <Box>
        <Heading size="sm" mb={2}>
          Findings
        </Heading>
        <List spacing={2}>
          {result.findings.map((finding, index) => (
            <ListItem key={index} display="flex" alignItems="center">
              <ListIcon as={FaCheckCircle} color="gray.500" />
              <Text>{finding}</Text>
            </ListItem>
          ))}
        </List>
      </Box>

      <Box>
        <Heading size="sm" mb={2}>
          Recommendations
        </Heading>
        <List spacing={2}>
          {result.recommendations.map((recommendation, index) => (
            <ListItem key={index} display="flex" alignItems="center">
              <ListIcon as={FaExclamationTriangle} color="orange.500" />
              <Text>{recommendation}</Text>
            </ListItem>
          ))}
        </List>
      </Box>
    </VStack>
  );
}; 